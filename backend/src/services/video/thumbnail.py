"""
services/video/thumbnail.py — извлечение превью-кадра из готового .mp4 (Фаза 7.1).

Чистый слой: ноль БД, ноль сети. Только ffmpeg/ffprobe над файлом.

Почему не «кадр на 1-й секунде» (как в исходном плане):
    стиль cinema/neon начинается с fade-in, а первая сцена может открываться
    затемнением -> превью получится чёрным прямоугольником. Плохо и для
    админки, и для YouTube custom thumbnail.
Решение: пробуем несколько таймкодов, у каждого мерим среднюю яркость
    (lavfi.signalstats.YAVG, 0..255), берём ПЕРВЫЙ достаточно светлый.
    Если все тёмные (легально: cinema-ролик) — берём самый светлый из них.

Все вызовы ffmpeg: nice -n 10 + -threads 2 + timeout (не душим TrendGen/fcwr).
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"
_NICE = shutil.which("nice")

# Доли длительности, на которых ищем кадр. 0.12 — уже после fade-in,
# но всё ещё «завязка» ролика (осмысленное превью).
PROBE_FRACTIONS = (0.12, 0.30, 0.50, 0.70)
MIN_TIMECODE_SEC = 0.5          # раньше 0.5с почти всегда fade-in
BRIGHTNESS_OK = 40.0            # YAVG >= 40 считаем «не чёрный кадр»
DEFAULT_WIDTH = 1080            # 1080x1920 подходит и админке, и YouTube
JPEG_QUALITY = 3                # -q:v 3 ~ визуально без потерь, 200-400 КБ

_YAVG_RE = re.compile(r"lavfi\.signalstats\.YAVG[=:]\s*([0-9.]+)")


class ThumbnailError(RuntimeError):
    """Доменная ошибка извлечения превью (файла нет, ffmpeg не смог)."""


@dataclass
class ThumbnailResult:
    path: str
    width: int
    height: int
    size_bytes: int
    timecode_sec: float
    brightness: float
    candidates_probed: int


def _run(cmd: list[str], timeout: int) -> subprocess.CompletedProcess:
    """ffmpeg/ffprobe с nice и захватом stderr. Не бросает сам — решает вызывающий."""
    full = ([_NICE, "-n", "10"] if _NICE else []) + cmd
    return subprocess.run(
        full,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def probe_duration(video_path: str) -> float:
    """Длительность видео в секундах через ffprobe. 0.0 если не определилась."""
    if not os.path.isfile(video_path):
        raise ThumbnailError(f"файл не найден: {video_path}")
    proc = _run(
        [
            FFPROBE, "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            video_path,
        ],
        timeout=30,
    )
    raw = (proc.stdout or "").strip()
    try:
        return max(float(raw), 0.0)
    except (TypeError, ValueError):
        logger.warning("thumbnail: не удалось прочитать duration из %s (%r)", video_path, raw)
        return 0.0


def measure_brightness(video_path: str, timecode_sec: float) -> float:
    """
    Средняя яркость кадра на timecode_sec (YAVG 0..255).
    -1.0 если измерить не получилось (не повод падать — просто не приоритетный кандидат).
    """
    proc = _run(
        [
            FFMPEG, "-nostdin", "-hide_banner", "-threads", "2",
            "-ss", f"{timecode_sec:.3f}", "-i", video_path,
            "-frames:v", "1",
            "-vf", "signalstats,metadata=print:key=lavfi.signalstats.YAVG",
            "-f", "null", "-",
        ],
        timeout=60,
    )
    # metadata=print пишет в stderr при -v info; на всякий случай смотрим оба потока
    haystack = f"{proc.stderr or ''}\n{proc.stdout or ''}"
    m = _YAVG_RE.search(haystack)
    if not m:
        return -1.0
    try:
        return float(m.group(1))
    except ValueError:
        return -1.0


def _probe_image(image_path: str) -> tuple[int, int]:
    """Реальные размеры готового jpg (верификация результата, как в compose.py)."""
    proc = _run(
        [
            FFPROBE, "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "csv=p=0:s=x",
            image_path,
        ],
        timeout=30,
    )
    raw = (proc.stdout or "").strip()
    try:
        w, h = raw.split("x")[:2]
        return int(w), int(h)
    except (ValueError, IndexError):
        raise ThumbnailError(f"не удалось прочитать размеры превью {image_path} (ffprobe: {raw!r})")


def pick_timecode(video_path: str, duration_sec: float) -> tuple[float, float, int]:
    """
    Выбрать таймкод для превью.
    Возвращает (timecode_sec, brightness, сколько кандидатов реально проверили).
    """
    if duration_sec <= 0:
        return MIN_TIMECODE_SEC, -1.0, 0

    candidates: list[float] = []
    for frac in PROBE_FRACTIONS:
        t = max(duration_sec * frac, MIN_TIMECODE_SEC)
        # не выходим за конец (последние 0.3с — возможный fade-out)
        t = min(t, max(duration_sec - 0.3, 0.0))
        if all(abs(t - existing) > 0.05 for existing in candidates):
            candidates.append(t)

    if not candidates:
        return MIN_TIMECODE_SEC, -1.0, 0

    best_t, best_b = candidates[0], -1.0
    probed = 0
    for t in candidates:
        b = measure_brightness(video_path, t)
        probed += 1
        logger.debug("thumbnail: t=%.2fs YAVG=%.1f", t, b)
        if b > best_b:
            best_t, best_b = t, b
        if b >= BRIGHTNESS_OK:
            return t, b, probed  # первый достаточно светлый — он же самый «ранний»

    # все тёмные: берём самый светлый (легальный кейс для cinema)
    logger.info(
        "thumbnail: все кандидаты тёмные (max YAVG=%.1f), берём t=%.2fs",
        best_b, best_t,
    )
    return best_t, best_b, probed


def extract_thumbnail(
    video_path: str,
    out_path: str,
    *,
    width: int = DEFAULT_WIDTH,
    timecode_sec: Optional[float] = None,
) -> ThumbnailResult:
    """
    Извлечь превью-кадр из video_path в out_path (.jpg).

    timecode_sec=None -> подбираем автоматически по яркости (рекомендуется).
    Атомарность: пишем в .part и os.replace (нет битых полу-файлов) —
    тот же приём, что в backgrounds.py.
    """
    if not os.path.isfile(video_path):
        raise ThumbnailError(f"исходное видео не найдено: {video_path}")

    duration = probe_duration(video_path)
    if timecode_sec is None:
        timecode_sec, brightness, probed = pick_timecode(video_path, duration)
    else:
        brightness, probed = measure_brightness(video_path, timecode_sec), 0

    os.makedirs(os.path.abspath(os.path.dirname(out_path)) or ".", exist_ok=True)
    tmp_path = f"{out_path}.part"

    proc = _run(
        [
            FFMPEG, "-nostdin", "-hide_banner", "-y", "-threads", "2",
            "-ss", f"{timecode_sec:.3f}", "-i", video_path,
            "-frames:v", "1",
            "-vf", f"scale={int(width)}:-2:flags=lanczos",
            "-q:v", str(JPEG_QUALITY),
            "-f", "image2",
            tmp_path,
        ],
        timeout=120,
    )
    if proc.returncode != 0 or not os.path.isfile(tmp_path):
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise ThumbnailError(
            f"ffmpeg не смог извлечь кадр (rc={proc.returncode}): "
            f"{(proc.stderr or '')[-500:]}"
        )

    os.replace(tmp_path, out_path)
    w, h = _probe_image(out_path)
    size = os.path.getsize(out_path)

    logger.info(
        "thumbnail: %s -> %s (%dx%d, %d КБ, t=%.2fs, YAVG=%.1f)",
        video_path, out_path, w, h, size // 1024, timecode_sec, brightness,
    )
    return ThumbnailResult(
        path=out_path,
        width=w,
        height=h,
        size_bytes=size,
        timecode_sec=round(timecode_sec, 3),
        brightness=round(brightness, 1),
        candidates_probed=probed,
    )


# =====================================================================
# Branded thumbnail — дизайнерское превью вместо захваченного кадра
# =====================================================================
# ЗАЧЕМ: YouTube показывает превью в поиске, в «Похожих» и в подписках.
# Кадр из ролика там проигрывает карточке с крупным текстом: зритель
# читает суть за долю секунды, а не разглядывает стоковый газон.
#
# ВНИМАНИЕ ПРО \\N: перенос строки в drawtext пишется как \\N. В Python это
# начало escape-последовательности \\N{...}, поэтому ВСЕ строки с ним —
# raw (r"..."), включая docstring'и. Иначе SyntaxError на импорте модуля.

_THUMB_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
_THUMB_W = 1080
_THUMB_H = 1920
# Символов в строке при fontsize=80. DejaVu Bold даёт ~42px на знак,
# полезная ширина ~960px -> ~22 знака.
_THUMB_LINE = 20


def _wrap_thumb(text: str, max_chars: int = _THUMB_LINE) -> str:
    r"""Перенос по словам для drawtext (разделитель \n). Без автопереноса."""
    words = (text or "").split()
    lines, cur = [], []
    for w in words:
        if cur and len(" ".join(cur + [w])) > max_chars:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return r"\n".join(lines)   # drawtext: перенос = \n


def _hex_to_ffmpeg(h: str) -> str:
    """'#RRGGBB' -> '0xRRGGBB'. Мусор -> тёмный дефолт."""
    h = (h or "").lstrip("#")
    return f"0x{h.upper()}" if len(h) == 6 else "0x0B0F14"


def _esc_thumb(t: str) -> str:
    r"""Экранирование текста для drawtext: \\ % : ' — как в compose.py."""
    if not t:
        return ""
    return (str(t).replace("\\", "\\\\").replace("%", "\\%")
            .replace(":", "\\:").replace("'", "\\'"))


def build_branded_thumbnail(
    hook_text: str,
    style: dict,
    out_path: str,
    *,
    bg_image: Optional[str] = None,
    match_line: Optional[str] = None,
    quality: int = 3,
) -> ThumbnailResult:
    """
    Генерирует 1080x1920 JPEG-превью: фон + затемнение + крупный текст хука.

    hook_text  — главная строка (обрезается до 80 символов).
    style      — пресет из styles.py (берём palette.accent / palette.bg).
    bg_image   — опц. фото-подложка (приглушается до 35% и кропится).
    match_line — опц. строка под хуком акцентным цветом («Реал — Барса»).

    Фон-картинка необязательна: без неё выходит чистая карточка на цвете
    палитры — это не хуже, а иногда читабельнее.
    """
    pal = (style or {}).get("palette", {}) or {}
    accent_ff = _hex_to_ffmpeg(pal.get("accent", "#4DA3FF"))
    bg_ff = _hex_to_ffmpeg(pal.get("bg", "#0B0F14"))

    hook_esc = _esc_thumb(_wrap_thumb((hook_text or "QuantBet").strip()[:80]))

    use_bg = bool(bg_image) and os.path.isfile(bg_image or "") \
        and os.path.getsize(bg_image) > 1024
    wm_abs = "/opt/quantbet/uploads/branding/watermark.png"
    use_wm = os.path.isfile(wm_abs) and os.path.getsize(wm_abs) > 64

    os.makedirs(os.path.abspath(os.path.dirname(out_path)) or ".", exist_ok=True)
    tmp_path = out_path + ".part"

    inputs: list = []
    fc: list = []
    idx = 0

    if use_bg:
        inputs += ["-loop", "1", "-i", os.path.abspath(bg_image)]
        fc.append(
            f"[{idx}:v]scale={_THUMB_W}:{_THUMB_H}:force_original_aspect_ratio=increase,"
            f"crop={_THUMB_W}:{_THUMB_H},format=rgba,"
            f"colorchannelmixer=aa=0.38[bgimg]"
        )
        fc.append(f"color=c={bg_ff}:s={_THUMB_W}x{_THUMB_H},format=rgba[solid]")
        fc.append("[solid][bgimg]overlay=0:0[base]")
        idx += 1
    else:
        fc.append(f"color=c={bg_ff}:s={_THUMB_W}x{_THUMB_H},format=rgba[base]")

    cur = "base"

    # Затемнение под текстом: drawbox вместо geq — тот тяжёлый и капризный.
    fc.append(f"[{cur}]drawbox=x=0:y=640:w={_THUMB_W}:h=1000:"
              f"color=black@0.72:t=fill[dim]")
    cur = "dim"

    # Акцентная полоса над хуком — якорь для глаза.
    fc.append(f"[{cur}]drawbox=x=(w-360)/2:y=790:w=360:h=8:"
              f"color={accent_ff}@0.95:t=fill[bar]")
    cur = "bar"

    fc.append(
        f"[{cur}]drawtext=fontfile={_THUMB_FONT}:text='{hook_esc}':"
        f"x=(w-tw)/2:y=860:fontsize=80:fontcolor=white:"
        f"line_spacing=16:borderw=4:bordercolor=black@0.85[t1]"
    )
    cur = "t1"

    if match_line:
        fc.append(
            f"[{cur}]drawtext=fontfile={_THUMB_FONT}:"
            f"text='{_esc_thumb(str(match_line).strip()[:46])}':"
            f"x=(w-tw)/2:y=1280:fontsize=52:fontcolor={accent_ff}:"
            f"borderw=3:bordercolor=black@0.8[t2]"
        )
        cur = "t2"

    fc.append(
        f"[{cur}]drawtext=fontfile={_THUMB_FONT}:text='QUANTBET.RU':"
        f"x=(w-tw)/2:y=1520:fontsize=38:fontcolor=white@0.75[brand]"
    )
    cur = "brand"

    if use_wm:
        inputs += ["-loop", "1", "-i", wm_abs]
        fc.append(f"[{idx}:v]scale=90:-1,format=rgba[wm]")
        fc.append(f"[{cur}][wm]overlay=W-w-32:32[wmo]")
        cur = "wmo"
        idx += 1

    fc.append(f"[{cur}]setsar=1,format=yuv420p[vout]")

    cmd = ([_NICE, "-n", "10"] if _NICE else []) + [
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-threads", "2",
        *inputs,
        "-filter_complex", ";".join(fc),
        "-map", "[vout]", "-frames:v", "1",
        "-q:v", str(quality), "-f", "image2", tmp_path,
    ]

    proc = _run(cmd, timeout=120)
    if proc.returncode != 0 or not os.path.isfile(tmp_path):
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        raise ThumbnailError(
            f"build_branded_thumbnail failed (rc={proc.returncode}): "
            f"{(proc.stderr or '')[-600:]}"
        )

    os.replace(tmp_path, out_path)
    w, h = _probe_image(out_path)
    size = os.path.getsize(out_path)
    logger.info("thumbnail[branded]: %dx%d %dКБ bg=%s -> %s",
                w, h, size // 1024, use_bg, out_path)
    return ThumbnailResult(
        path=out_path, width=w, height=h, size_bytes=size,
        timecode_sec=0.0, brightness=100.0, candidates_probed=0,
    )
