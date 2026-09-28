"""
services/video/tts.py — Синтез озвучки.

БЭКЕНДЫ (TTS_BACKEND в .env):
  yandex — Yandex SpeechKit v1 (основной). Легален для коммерции.
  edge   — edge-tts (Microsoft). Фолбэк: включается сам при сбое SpeechKit.

Silero удалён намеренно: лицензия CC BY-NC-SA 4.0 запрещает коммерческое
использование, а QuantBet — платный сервис.

Контракт для остального конвейера НЕ МЕНЯЛСЯ:
  synthesize(text, voice_profile, out_path, voice_id=None) -> TTSResult
  synthesize_script(scenes, voice_profile, out_dir, ...)   -> ScriptAudioResult

Обработка голоса (_VOICE_FX) применяется к ЛЮБОМУ бэкенду: компрессия +
эквализация + микро-реверб убирают «голость» синтетической речи.
Длительность меряется ПОСЛЕ обработки (atempo меняет её) — тайминги сцен
и субтитров остаются точными.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import subprocess
import time
from dataclasses import dataclass, asdict
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

# --- Выбор бэкенда ---
TTS_BACKEND = (os.environ.get("TTS_BACKEND") or "yandex").strip().lower()
YANDEX_KEY = (os.environ.get("YANDEX_SPEECHKIT_KEY") or "").strip()
_YANDEX_URL = "https://tts.api.cloud.yandex.net/speech/v1/tts:synthesize"
_YANDEX_TIMEOUT = 30.0

_TTS_RETRIES = 3
_TTS_BACKOFF = (2.0, 5.0)

# --- Радийная обработка речи ---
# highpass  — срезает низовой гул
# eq 200    — минус «бубнёж» в нижней середине
# eq 3000   — плюс присутствие: разборчивость в телефонном динамике
# acompressor — плотная ровная динамика, голос «ближе»
# aecho     — 12мс микро-пространство: речь не в вакууме
# atempo    — +6%: убирает вялость, высота тона не меняется
_VOICE_FX = (
    "highpass=f=85,"
    "equalizer=f=3000:t=q:w=2:g=2,"
    "acompressor=threshold=-24dB:ratio=2:attack=15:release=250:makeup=1,"
    "aecho=0.85:0.9:12:0.06"
)

# --- Yandex: профиль -> голос/амплуа/темп ---
# Голоса отобраны прослушиванием 30.08.2026 (ermil / alena / jane).
# emotion поддерживают не все голоса; где не поддерживается — ключ опускаем.
_YANDEX_PRESETS: dict[str, dict] = {
    # прогнозы: мужской ровный — вес и доверие к цифре
    "confident": {"voice": "ermil", "emotion": "good",    "speed": "1.08"},
    # образование: женский нейтральный — спокойное объяснение
    "calm":      {"voice": "alena", "emotion": "neutral", "speed": "1.0"},
    # итоги недели: женский живой — динамика
    "energetic": {"voice": "jane",  "emotion": "neutral", "speed": "1.0"},
    # реакция на новость: живой, чуть быстрее нормы
    "emotional": {"voice": "jane",  "emotion": "neutral", "speed": "1.0"},
    # цитаты: мужской, медленнее — пауза работает на смысл
    "deep":      {"voice": "ermil", "emotion": "neutral", "speed": "0.95"},
}
_YANDEX_ALT = {"ermil": "alena", "alena": "jane", "jane": "alena"}

# --- edge-tts фолбэк ---
_EDGE_MALE = "ru-RU-DmitryNeural"
_EDGE_FEMALE = "ru-RU-SvetlanaNeural"
_EDGE_PRESETS: dict[str, dict] = {
    "confident": {"voice": _EDGE_MALE,   "rate": "+10%", "pitch": "+0Hz"},
    "calm":      {"voice": _EDGE_FEMALE, "rate": "+4%",  "pitch": "-2Hz"},
    "energetic": {"voice": _EDGE_FEMALE, "rate": "+14%", "pitch": "+3Hz"},
    "emotional": {"voice": _EDGE_FEMALE, "rate": "+13%", "pitch": "+2Hz"},
    "deep":      {"voice": _EDGE_MALE,   "rate": "+0%",  "pitch": "-3Hz"},
    # Для хайлайтов: живой комментатор с динамикой
    "commentator": {"voice": _EDGE_MALE, "rate": "+15%", "pitch": "+2Hz"},
    "commentator_excited": {"voice": _EDGE_MALE, "rate": "+22%", "pitch": "+5Hz"},
    "commentator_calm": {"voice": _EDGE_MALE, "rate": "+8%", "pitch": "+0Hz"},
}

# Совместимость: на эти имена может ссылаться внешний код/тесты.
PROFILE_PRESETS = _YANDEX_PRESETS
VOICE_MALE = "ermil"
VOICE_FEMALE = "alena"

SCENE_TEXT_KEY = "narration"

# Аббревиатуры -> фонетика. Применяется ТОЛЬКО к тексту для синтеза:
# в субтитрах и БД остаётся исходное написание («ЦСКА»).
_TTS_SAY_AS = {
    "ЦСКА": "Цэ-Эс-Ка", "ПСЖ": "Пэ-Эс-Жэ", "РПЛ": "Эр-Пэ-Эл",
    "АПЛ": "А-Пэ-Эл", "МЮ": "Эм-Ю", "РФС": "Эр-Эф-Эс",
    "ФНЛ": "Эф-Эн-Эл", "МЛС": "Эм-Эл-Эс", "ЛЧ": "Эл-Че",
    "ЧМ": "Че-Эм", "ЧЕ": "Че-Е", "xG": "икс-джи", "VAR": "ВАР",
}
_TTS_SAY_AS_RX = re.compile(
    r"\b(" + "|".join(sorted(map(re.escape, _TTS_SAY_AS), key=len, reverse=True)) + r")\b"
)


class TTSError(RuntimeError):
    """Ошибка синтеза/замера длительности."""


@dataclass
class TTSResult:
    path: str
    duration_sec: float
    voice: str
    rate: str
    pitch: str
    size_bytes: int

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class SceneAudio:
    index: int
    role: Optional[str]
    audio_path: str
    duration_sec: float
    start_offset_sec: float


@dataclass
class ScriptAudioResult:
    scenes: list
    total_duration_sec: float
    voice: str
    scene_count: int

    def as_dict(self) -> dict:
        return {
            "scenes": self.scenes,
            "total_duration_sec": self.total_duration_sec,
            "voice": self.voice,
            "scene_count": self.scene_count,
        }


def _say_as(text: str) -> str:
    if not text:
        return text
    return _TTS_SAY_AS_RX.sub(lambda m: _TTS_SAY_AS[m.group(1)], text)


# Ударения для SpeechKit: '+' перед ударной гласной.
# Наполнять ТОЛЬКО по услышанным ошибкам.
_STRESS: dict = {}


def _normalize_speech(text: str) -> str:
    """Пробел после .!?: если его нет; схлопывание пробелов."""
    if not text:
        return text
    text = re.sub(r"([.!?])(?=[А-ЯЁA-Z])", r"\1 ", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    for w, st in _STRESS.items():
        text = re.sub(rf"\b{re.escape(w)}\b", st, text, flags=re.IGNORECASE)
    return text.strip()


def _to_ssml(text: str) -> str:
    """
    Паузы вместо интонации. <emphasis> движком не поддерживается,
    поэтому логическое ударение задаём тишиной перед словом.
    """
    t = (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    t = re.sub(r"\s+[—–-]\s+", ' <break time="500ms"/> ', t)
    t = re.sub(r"([.!?])\s+", r'\1 <break time="350ms"/> ', t)
    return f"<speak>{t}</speak>"


def _yandex_preset(profile: str, voice_id: Optional[str]) -> dict:
    p = dict(_YANDEX_PRESETS.get(profile, _YANDEX_PRESETS["confident"]))
    if voice_id and voice_id.endswith("_b"):
        p["voice"] = _YANDEX_ALT.get(p["voice"], p["voice"])
    return p


def _edge_preset(profile: str, voice_id: Optional[str]) -> dict:
    p = dict(_EDGE_PRESETS.get(profile, _EDGE_PRESETS["confident"]))
    if voice_id and voice_id.endswith("_b"):
        p["voice"] = _EDGE_FEMALE if p["voice"] == _EDGE_MALE else _EDGE_MALE
    return p


def _ffprobe_duration_sec(path: str) -> float:
    """Длительность аудио по факту файла (после обработки)."""
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "json", path],
            capture_output=True, text=True, timeout=30, check=True,
        )
        dur = float(json.loads(out.stdout or "{}").get("format", {}).get("duration", 0.0))
        if dur <= 0:
            raise TTSError(f"ffprobe вернул нулевую длительность: {path}")
        return round(dur, 3)
    except subprocess.CalledProcessError as e:
        raise TTSError(f"ffprobe упал: {e.stderr}") from e
    except (ValueError, json.JSONDecodeError) as e:
        raise TTSError(f"ffprobe не разобрал вывод: {e}") from e


def _apply_voice_fx(raw_path: str, out_path: str) -> None:
    """
    Радийная обработка raw -> out. При сбое просто копируем сырой файл:
    отсутствие обработки не повод терять ролик.
    """
    try:
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
             "-i", raw_path, "-af", _VOICE_FX,
             "-codec:a", "libmp3lame", "-b:a", "160k", out_path],
            capture_output=True, text=True, timeout=120, check=True,
        )
    except subprocess.CalledProcessError as e:
        logger.warning("tts: voice_fx не применился, беру сырой звук: %s",
                       (e.stderr or "")[:300])
        shutil_copy(raw_path, out_path)


def shutil_copy(src: str, dst: str) -> None:
    import shutil as _sh
    _sh.copy2(src, dst)


# =====================================================================
# Бэкенд 1: Yandex SpeechKit
# =====================================================================
def _synthesize_yandex(text: str, preset: dict, raw_path: str) -> str:
    """
    SpeechKit v1 -> mp3 на диск. Возвращает имя голоса.
    Бросает TTSError при любом не-200 (вызывающий решает про фолбэк).
    """
    if not YANDEX_KEY:
        raise TTSError("YANDEX_SPEECHKIT_KEY не задан")

    spoken = _say_as(_normalize_speech(text))
    data = {
        "ssml": _to_ssml(spoken),
        "lang": "ru-RU",
        "voice": preset["voice"],
        "speed": preset.get("speed", "1.0"),
        "format": "mp3",
    }
    if preset.get("emotion"):
        data["emotion"] = preset["emotion"]

    try:
        r = httpx.post(_YANDEX_URL,
                       headers={"Authorization": f"Api-Key {YANDEX_KEY}"},
                       data=data, timeout=_YANDEX_TIMEOUT)
    except Exception as e:  # noqa: BLE001 — сеть
        raise TTSError(f"SpeechKit сеть: {e}") from e

    if r.status_code != 200:
        # SSML не принят — второй заход обычным текстом.
        logger.warning("tts: ssml отклонён (HTTP %s), повтор plain: %s",
                       r.status_code, r.text[:200])
        data.pop("ssml", None)
        data["text"] = spoken
        try:
            r = httpx.post(_YANDEX_URL,
                           headers={"Authorization": f"Api-Key {YANDEX_KEY}"},
                           data=data, timeout=_YANDEX_TIMEOUT)
        except Exception as e:  # noqa: BLE001 — сеть
            raise TTSError(f"SpeechKit сеть (plain): {e}") from e
    if r.status_code != 200:
        raise TTSError(f"SpeechKit HTTP {r.status_code}: {r.text[:200]}")
    if not r.content:
        raise TTSError("SpeechKit вернул пустой ответ")

    with open(raw_path, "wb") as f:
        f.write(r.content)
    return preset["voice"]


# =====================================================================
# Бэкенд 2: edge-tts (фолбэк)
# =====================================================================
async def _edge_async(text: str, voice: str, rate: str, pitch: str, out: str) -> None:
    import edge_tts
    await edge_tts.Communicate(text=_say_as(_normalize_speech(text)), voice=voice,
                               rate=rate, pitch=pitch).save(out)


def _synthesize_edge(text: str, preset: dict, raw_path: str) -> str:
    try:
        asyncio.run(_edge_async(text, preset["voice"], preset["rate"],
                                preset["pitch"], raw_path))
    except Exception as e:  # noqa: BLE001
        raise TTSError(f"edge-tts: {e}") from e
    return preset["voice"]


# =====================================================================
# Публичный синтез
# =====================================================================
def synthesize(
    text: str,
    voice_profile: str,
    out_path: str,
    voice_id: Optional[str] = None,
) -> TTSResult:
    """
    Озвучка text -> out_path (.mp3) с радийной обработкой.

    Порядок: TTS_BACKEND (по умолчанию yandex) с ретраями; при полном отказе —
    автоматический фолбэк на edge-tts. Ролик собирается в любом случае.
    """
    text = (text or "").strip()
    if not text:
        raise TTSError("пустой текст для синтеза")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    raw_path = out_path + ".raw.mp3"

    used_voice: Optional[str] = None
    errors: list = []

    order = ["yandex", "edge"] if TTS_BACKEND != "edge" else ["edge"]
    for backend in order:
        preset = (_yandex_preset(voice_profile, voice_id) if backend == "yandex"
                  else _edge_preset(voice_profile, voice_id))
        for attempt in range(_TTS_RETRIES):
            try:
                used_voice = (_synthesize_yandex(text, preset, raw_path)
                              if backend == "yandex"
                              else _synthesize_edge(text, preset, raw_path))
                break
            except TTSError as e:
                errors.append(f"{backend}#{attempt + 1}: {e}")
                try:
                    if os.path.exists(raw_path):
                        os.remove(raw_path)
                except OSError:
                    pass
                if attempt < _TTS_RETRIES - 1:
                    time.sleep(_TTS_BACKOFF[min(attempt, len(_TTS_BACKOFF) - 1)])
        if used_voice:
            if backend != order[0]:
                logger.warning("tts: фолбэк на %s (основной не ответил)", backend)
            break

    if not used_voice:
        raise TTSError("синтез не удался: " + " | ".join(errors[-4:]))

    if not os.path.exists(raw_path) or os.path.getsize(raw_path) == 0:
        raise TTSError(f"бэкенд не создал файл: {raw_path}")

    _apply_voice_fx(raw_path, out_path)
    try:
        os.remove(raw_path)
    except OSError:
        pass

    if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
        raise TTSError(f"выходной файл пуст: {out_path}")

    return TTSResult(
        path=out_path,
        duration_sec=_ffprobe_duration_sec(out_path),
        voice=used_voice,
        rate="", pitch="",
        size_bytes=os.path.getsize(out_path),
    )


def synthesize_script(
    scenes: list,
    voice_profile: str,
    out_dir: str,
    voice_id: Optional[str] = None,
    filename_prefix: str = "scene",
    progress_cb=None,
) -> ScriptAudioResult:
    """
    Озвучивает narration каждой сцены отдельным mp3 и собирает манифест
    (audio_path / duration_sec / start_offset_sec). Сцены без текста
    остаются в манифесте без звука — визуал не теряется.
    """
    if not isinstance(scenes, list) or not scenes:
        raise TTSError("synthesize_script: пустой список сцен")

    os.makedirs(os.path.abspath(out_dir), exist_ok=True)
    chosen = _yandex_preset(voice_profile, voice_id)["voice"]

    enriched: list = []
    cursor = 0.0
    any_audio = False
    total = len(scenes)

    for i, scene in enumerate(scenes):
        item = dict(scene) if isinstance(scene, dict) else {"raw": scene}
        text = (item.get(SCENE_TEXT_KEY) or "").strip() if isinstance(scene, dict) else ""

        if not text:
            item["audio_path"] = None
            item["duration_sec"] = 0.0
            item["start_offset_sec"] = round(cursor, 3)
            enriched.append(item)
            if progress_cb:
                progress_cb(i + 1, total)
            continue

        res = synthesize(text=text, voice_profile=voice_profile,
                         out_path=os.path.join(out_dir, f"{filename_prefix}_{i}.mp3"),
                         voice_id=voice_id)
        item["audio_path"] = res.path
        item["duration_sec"] = res.duration_sec
        item["start_offset_sec"] = round(cursor, 3)
        cursor += res.duration_sec
        any_audio = True
        enriched.append(item)
        if progress_cb:
            progress_cb(i + 1, total)

    if not any_audio:
        raise TTSError("synthesize_script: ни одна сцена не содержала текста")

    return ScriptAudioResult(scenes=enriched, total_duration_sec=round(cursor, 3),
                             voice=chosen, scene_count=total)


def _validate_presets() -> None:
    """Все профили из formats.py покрыты пресетами обоих бэкендов."""
    from src.services.video.formats import VOICE_PROFILES
    for vp in VOICE_PROFILES:
        assert vp in _YANDEX_PRESETS, f"нет Yandex-пресета для '{vp}'"
        assert vp in _EDGE_PRESETS, f"нет edge-пресета для '{vp}'"
