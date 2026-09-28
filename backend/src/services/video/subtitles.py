"""
services/video/subtitles.py — караоке .ass через force-align (Фаза 4.1/4.2 v2).

СТРАТЕГИЯ (Путь A): текст мы ЗНАЕМ (scene["narration"] из скрипта) — он эталонный
(бренд "QuantBet", термины "Сити"/"Бавария"/"тотал" пишутся правильно). От Whisper
берём ТОЛЬКО ТАЙМИНГ: диапазон реальной речи в сцене + позиции пауз между словами.
НАШ текст выравниваем (align) на этот диапазон -> субтитры всегда корректны, а
появляются/подсвечиваются синхронно с озвучкой.

Почему не текст Whisper: на чистой TTS он ослышивается на англицизмах/именах
("QuantBet"->"коан-бед", "Сити"->"сети"). Для брендового видео это брак.

ФОРМА: сцена бьётся на ПОД-ФРАЗЫ по 3-5 слов (режем по пунктуации '. , — ?!' и
паузам Whisper). Каждая под-фраза = отдельный Dialogue крупно (читабельно на 1080px
вертикали). Внутри под-фразы — караоке {\\kf} по НАШИМ словам (пропорц. длине).

ТАЙМИНГ:
  * Whisper даёт слова с (start,end) ОТ 0 внутри scene_N.mp3.
  * speech_start = start первого слова, speech_end = end последнего (реальная речь).
  * НАШ narration -> список слов -> группируем в под-фразы.
  * Диапазон [speech_start..speech_end] делим между под-фразами пропорц. числу
    символов; внутри под-фразы делим между словами так же.
  * + scene["start_offset_sec"] = абсолютный таймлайн ролика. Кламп по границе сцены.

np.float64: faster-whisper возвращает numpy -> ВСЕ тайминги через float().

⚠️ АВТОРСКОЕ ПРАВО: Whisper слушает ТОЛЬКО нашу же TTS-озвучку (для тайминга наших
субтитров). Чужой контент не транскрибируем.

Только faster-whisper (модель в образе) + styles.py. Ни БД, ни сети.
Модель грузится ЛЕНИВО и КЭШИРУЕТСЯ на процесс.
"""
from __future__ import annotations

import os
import re
import logging
from dataclasses import dataclass, field
from typing import Optional

from faster_whisper import WhisperModel

from src.services.video.styles import get_style

logger = logging.getLogger(__name__)

# --- Модель Whisper (ленивый синглтон на процесс) ---
_WHISPER_MODEL_SIZE = "base"
_WHISPER_DEVICE = "cpu"
_WHISPER_COMPUTE = "int8"
_MODEL: Optional[WhisperModel] = None

# --- Параметры разбивки на под-фразы ---
_PHRASE_MAX_WORDS = 5          # максимум слов в под-фразе
# Лимит по символам. Ограничения по словам не хватало: «что текущий
# оптимизм вокруг ЦСКА» — ровно 5 слов, но 31 символ, и строка вылезала
# за края кадра. При font_size 64 и полях 60px полезная ширина ~960px,
# DejaVu Sans даёт ~34px на символ -> помещается ~26 знаков.
_PHRASE_MAX_CHARS = 26
_PHRASE_MIN_WORDS = 3          # желаемый минимум (мягкий; хвост может быть короче)
# знаки, после слова с которыми ЖЕЛАТЕЛЬНО закрыть под-фразу (смысловая граница)
_BREAK_AFTER = re.compile(r"[.!?…,;:—–]$")
# минимальная длительность караоке-слога (сотые сек) чтобы \kf не был нулевым
_MIN_KF_CS = 5


def _get_model() -> WhisperModel:
    global _MODEL
    if _MODEL is None:
        logger.info("subtitles: загрузка Whisper '%s' (%s/%s)",
                    _WHISPER_MODEL_SIZE, _WHISPER_DEVICE, _WHISPER_COMPUTE)
        _MODEL = WhisperModel(
            _WHISPER_MODEL_SIZE, device=_WHISPER_DEVICE, compute_type=_WHISPER_COMPUTE
        )
    return _MODEL


class SubtitlesError(RuntimeError):
    """Ошибка тайминга/генерации субтитров."""


# =====================================================================
# HEX -> ASS цвет  (ПРОВЕРЕНО, не менять)
# =====================================================================
def hex_to_ass_color(hex_color: str, alpha: str = "00") -> str:
    """'#RRGGBB' -> '&HAABBGGRR' (ASS: alpha + BGR). alpha '00'=непрозрачно."""
    h = (hex_color or "").lstrip("#")
    if len(h) != 6:
        raise SubtitlesError(f"невалидный HEX-цвет: {hex_color!r}")
    rr, gg, bb = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha.upper()}{bb.upper()}{gg.upper()}{rr.upper()}"


# position (styles.py) -> ASS alignment (\an) + вертикальный margin
# margin_v — отступ от края кадра (1920px). Субтитры подняты:
# на 120px они лезли в нижнюю плашку прогноза и в интерфейс площадки
# (кнопки/подпись перекрывают низ вертикального видео примерно на 300px).
_POSITION_MAP = {
    # an5 (истинный центр) закрывал главный объект кадра — лицо человека,
    # герб, ключевой момент. В вертикальном видео центр — самое ценное
    # место, отдавать его тексту нельзя. an2 (привязка к низу) + отступ
    # 640px: текст на ~66% высоты — ниже центра, но выше UI-зоны Shorts
    # (лайки/подписка/описание занимают нижние ~300px).
    "center":      {"an": 2, "margin_v": 640},
    # 540, не 440: на 440 нижний край двух строк (1480) заходил на
    # плашку прогноза (её верх — 1450). 70px зазора.
    "bottom":      {"an": 2, "margin_v": 540},
    "lower_third": {"an": 2, "margin_v": 560},
}


# =====================================================================
# Структуры
# =====================================================================
@dataclass
class Word:
    """Одно НАШЕ слово с абсолютным таймингом (сек)."""
    start: float
    end: float
    text: str


@dataclass
class SubtitleLine:
    """Под-фраза = один Dialogue (3-5 наших слов) с караоке-подсветкой."""
    start: float
    end: float
    words: list  # list[Word]


@dataclass
class SubtitlesResult:
    ass_path: str
    line_count: int
    word_count: int
    total_duration_sec: float
    scenes_with_audio: int
    scenes_skipped: int
    meta: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "ass_path": self.ass_path,
            "line_count": self.line_count,
            "word_count": self.word_count,
            "total_duration_sec": self.total_duration_sec,
            "scenes_with_audio": self.scenes_with_audio,
            "scenes_skipped": self.scenes_skipped,
            "meta": self.meta,
        }


# =====================================================================
# Whisper -> диапазон речи сцены (ТОЛЬКО тайминг, текст игнорируем)
# =====================================================================
def _whisper_speech_range(audio_path: str, language: str = "ru") -> tuple:
    """
    Прогоняет scene_N.mp3, возвращает (speech_start, speech_end) в сек ОТ 0 —
    реальный диапазон речи (start 1-го слова .. end последнего). Текст Whisper
    НЕ используется (мы берём наш narration). np.float64 -> float.

    Возвращает (None, None) если Whisper не нашёл ни одного слова.
    """
    if not os.path.exists(audio_path):
        raise SubtitlesError(f"аудио сцены не найдено: {audio_path}")

    model = _get_model()
    segments, _info = model.transcribe(
        audio_path,
        language=language,
        word_timestamps=True,
        vad_filter=False,  # наша TTS без шумовых пауз; VAD может съесть края
    )

    starts: list = []
    ends: list = []
    for seg in segments:
        for w in (seg.words or []):
            if (w.word or "").strip():
                starts.append(float(w.start))
                ends.append(float(w.end))

    if not starts:
        return (None, None)
    return (min(starts), max(ends))


# =====================================================================
# НАШ текст -> под-фразы по 3-5 слов (по пунктуации)
# =====================================================================
def _split_into_phrases(narration: str) -> list:
    """
    Бьёт НАШ narration на под-фразы (list[list[str]] — списки слов).
    Правила: <= _PHRASE_MAX_WORDS слов; закрываем раньше, если слово кончается
    знаком препинания (_BREAK_AFTER) И уже набрано >= _PHRASE_MIN_WORDS слов
    (не дробим слишком мелко на запятых внутри коротких групп).
    """
    tokens = (narration or "").split()
    if not tokens:
        return []

    phrases: list = []
    cur: list = []
    for tok in tokens:
        # Лимит символов проверяем ДО добавления токена. Если считать после,
        # переполнивший токен уже лежит внутри фразы и строка выезжает за
        # край кадра — так «что текущий оптимизм вокруг» давало 27 знаков
        # при лимите 26, а «ЦСКА держится на серии домашних» все 31.
        if cur and len(" ".join(cur)) + 1 + len(tok) > _PHRASE_MAX_CHARS:
            phrases.append(cur)
            cur = []
        cur.append(tok)
        hit_punct = bool(_BREAK_AFTER.search(tok))
        if len(cur) >= _PHRASE_MAX_WORDS:
            phrases.append(cur)
            cur = []
        elif hit_punct and len(cur) >= _PHRASE_MIN_WORDS:
            phrases.append(cur)
            cur = []
    if cur:
        # хвост: если он совсем короткий (1 слово) и есть предыдущая фраза с запасом —
        # приклеиваем к предыдущей, чтобы не мелькала одинокая «частица».
        if (len(cur) == 1 and phrases
                and len(phrases[-1]) < _PHRASE_MAX_WORDS
                and len(" ".join(phrases[-1] + cur)) <= _PHRASE_MAX_CHARS):
            phrases[-1].extend(cur)
        else:
            phrases.append(cur)
    return phrases


def _word_weight(token: str) -> float:
    """
    Вес слова для пропорц. распределения времени = кол-во букв/цифр
    + небольшой бонус за завершающий знак препинания (там микропауза речи).
    Минимум 1.0 чтобы короткие слова/знаки не получили нулевое время.
    """
    letters = sum(1 for c in token if c.isalnum())
    w = float(max(1, letters))
    if _BREAK_AFTER.search(token):
        w += 1.5  # микропауза после знака препинания
    return w


# =====================================================================
# Align: НАШ текст на [speech_start..speech_end] -> под-фразы с таймингом
# =====================================================================
def _align_scene(
    narration: str,
    speech_start: float,
    speech_end: float,
    scene_offset: float,
    scene_duration: float,
) -> list:
    """
    Возвращает list[SubtitleLine] для одной сцены: НАШИ под-фразы, разложенные по
    диапазону речи Whisper, с абсолютным таймингом (offset + кламп по сцене).

    Распределение двухуровневое:
      1) весь диапазон делим между под-фразами пропорц. сумме весов их слов;
      2) внутри под-фразы делим между словами пропорц. весам.
    """
    phrases = _split_into_phrases(narration)
    if not phrases:
        return []

    scene_offset = float(scene_offset)
    scene_end_abs = scene_offset + float(scene_duration)

    # абсолютные границы речи (с offset), кламп в сцену
    abs_start = max(scene_offset, min(scene_offset + float(speech_start), scene_end_abs))
    abs_end = max(abs_start, min(scene_offset + float(speech_end), scene_end_abs))
    total_span = abs_end - abs_start
    if total_span <= 0:
        # вырожденный случай: раздаём равномерно по duration
        abs_start = scene_offset
        abs_end = scene_end_abs
        total_span = max(0.001, abs_end - abs_start)

    # веса под-фраз = сумма весов слов
    phrase_weights = [sum(_word_weight(t) for t in ph) for ph in phrases]
    weight_sum = sum(phrase_weights) or 1.0

    lines: list = []
    cursor = abs_start
    for ph, pw in zip(phrases, phrase_weights):
        ph_dur = total_span * (pw / weight_sum)
        ph_start = cursor
        ph_end = min(cursor + ph_dur, abs_end)
        if ph_end <= ph_start:
            ph_end = min(ph_start + 0.05, scene_end_abs)
        cursor = ph_end

        # раздача внутри под-фразы между словами
        w_weights = [_word_weight(t) for t in ph]
        w_sum = sum(w_weights) or 1.0
        inner_span = ph_end - ph_start
        words: list = []
        wcur = ph_start
        for tok, ww in zip(ph, w_weights):
            wdur = inner_span * (ww / w_sum)
            ws = wcur
            we = min(wcur + wdur, ph_end)
            if we <= ws:
                we = min(ws + 0.03, ph_end)
            wcur = we
            words.append(Word(start=round(ws, 3), end=round(we, 3), text=tok))

        if words:
            lines.append(SubtitleLine(
                start=round(words[0].start, 3),
                end=round(words[-1].end, 3),
                words=words,
            ))
    return lines


# =====================================================================
# .ass сборка  (шапка/тайм-формат ПРОВЕРЕНЫ, не менять)
# =====================================================================
def _ass_header(style: dict) -> str:
    sub = style["subtitle"]
    pos = _POSITION_MAP.get(sub["position"], _POSITION_MAP["center"])

    font_name = style["font_name"]
    font_size = int(sub["font_size"])
    outline_px = int(sub.get("outline_px", 3))

    primary = hex_to_ass_color(sub["karaoke_highlight"])       # УЖЕ спетое (акцент)
    secondary = hex_to_ass_color(style["palette"]["text"])     # ещё не спето
    outline = hex_to_ass_color(style["palette"]["outline"])
    back = hex_to_ass_color(style["palette"]["outline"])

    an = pos["an"]
    margin_v = pos["margin_v"]

    return (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n"
        "ScaledBorderAndShadow: yes\n"
        "WrapStyle: 2\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Karaoke,{font_name},{font_size},{primary},{secondary},"
        f"{outline},{back},1,0,0,0,"
        f"100,100,0,0,1,{outline_px},0,"
        f"{an},60,60,{margin_v},1\n"
        "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )


def _fmt_ass_time(t: float) -> str:
    if t < 0:
        t = 0.0
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    cs = int(round((t - int(t)) * 100))
    if cs == 100:
        cs = 0
        s += 1
        if s == 60:
            s = 0
            m += 1
            if m == 60:
                m = 0
                h += 1
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _build_karaoke_dialogue(line: SubtitleLine) -> str:
    """Один Dialogue с {\\kf<cs>} по НАШИМ словам под-фразы."""
    parts: list = []
    for w in line.words:
        dur_cs = max(_MIN_KF_CS, int(round((w.end - w.start) * 100)))
        safe = w.text.replace("{", "(").replace("}", ")")
        parts.append(f"{{\\kf{dur_cs}}}{safe}")
    text = " ".join(parts)
    start = _fmt_ass_time(line.start)
    end = _fmt_ass_time(line.end)
    return f"Dialogue: 0,{start},{end},Karaoke,,0,0,0,,{text}\n"


# =====================================================================
# Публичный вход  (контракт СТАБИЛЕН — не менять сигнатуру)
# =====================================================================
def build_subtitles(
    scenes: list,
    style_key: str,
    out_path: str,
    language: str = "ru",
) -> SubtitlesResult:
    """
    Сцены (job.scenes: narration/audio_path/duration_sec/start_offset_sec) + стиль
    -> ОДИН .ass караоке-файл на весь ролик, где ТЕКСТ = наш narration, а ТАЙМИНГ
    выровнен по речи Whisper. Каждая под-фраза (3-5 слов) = отдельный Dialogue.
    """
    if not isinstance(scenes, list) or not scenes:
        raise SubtitlesError("build_subtitles: пустой или невалидный список сцен")

    style = get_style(style_key)

    all_lines: list = []
    word_count = 0
    scenes_with_audio = 0
    scenes_skipped = 0
    max_end = 0.0

    for i, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            scenes_skipped += 1
            continue
        audio_path = scene.get("audio_path")
        narration = (scene.get("narration") or "").strip()
        if not audio_path or not narration:
            scenes_skipped += 1
            continue

        offset = float(scene.get("start_offset_sec", 0.0) or 0.0)
        duration = float(scene.get("duration_sec", 0.0) or 0.0)
        if duration <= 0:
            logger.warning("subtitles: сцена %s без duration_sec -> пропуск", i)
            scenes_skipped += 1
            continue

        sp_start, sp_end = _whisper_speech_range(audio_path, language=language)
        if sp_start is None:
            # Whisper ничего не услышал -> раскладываем наш текст равномерно по сцене
            logger.warning("subtitles: сцена %s Whisper пусто -> равномерный fallback", i)
            sp_start, sp_end = 0.0, duration

        lines = _align_scene(
            narration=narration,
            speech_start=sp_start,
            speech_end=sp_end,
            scene_offset=offset,
            scene_duration=duration,
        )
        if not lines:
            scenes_skipped += 1
            continue

        all_lines.extend(lines)
        for ln in lines:
            word_count += len(ln.words)
            max_end = max(max_end, ln.end)
        scenes_with_audio += 1

    if not all_lines:
        raise SubtitlesError(
            "build_subtitles: ни одна сцена не дала субтитров "
            f"(scenes={len(scenes)}, skipped={scenes_skipped})"
        )

    out_dir = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(out_dir, exist_ok=True)

    body_parts = [_ass_header(style)]
    for line in all_lines:
        body_parts.append(_build_karaoke_dialogue(line))
    ass_text = "".join(body_parts)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(ass_text)

    if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
        raise SubtitlesError(f"не удалось записать .ass: {out_path}")

    logger.info(
        "subtitles: OK style=%s phrases=%s words=%s dur=%.2fs (audio=%s skip=%s) -> %s",
        style_key, len(all_lines), word_count, max_end,
        scenes_with_audio, scenes_skipped, out_path,
    )

    return SubtitlesResult(
        ass_path=out_path,
        line_count=len(all_lines),
        word_count=word_count,
        total_duration_sec=round(max_end, 3),
        scenes_with_audio=scenes_with_audio,
        scenes_skipped=scenes_skipped,
        meta={
            "style": style_key,
            "font_name": style["font_name"],
            "position": style["subtitle"]["position"],
            "language": language,
            "model": _WHISPER_MODEL_SIZE,
            "align_mode": "our_text_whisper_timing",
            "phrase_max_words": _PHRASE_MAX_WORDS,
        },
    )
