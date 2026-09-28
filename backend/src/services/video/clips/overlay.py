"""
QuantBet Clips — аналитический оверлей для клипов матчей.

Принцип: реальные кадры матча как есть, лого QuantBet слева вверху
(как у всех роликов), аналитика — в озвучке (TTS), не поверх кадра.

Единственная функция: burn_watermark — та же логика что у compose.py,
просто вынесена для явного использования в clips-пайплайне.
"""
from __future__ import annotations

import logging
import os

from src.services.video.compose import _run_ffmpeg, _abspath, _valid_file

logger = logging.getLogger(__name__)

_WM_PATH = "/app/uploads/branding/watermark.png"
_WM_SIZE = 120          # ширина лого в пикселях
_WM_MARGIN = 20         # отступ от края
_WM_ALPHA = 0.85        # прозрачность лого (0..1)


def burn_watermark(input_path: str, output_path: str, timeout: int = 600) -> str:
    """
    Накладывает watermark.png слева вверху поверх видео.
    Аудио копируется без перекодирования.
    Если файл лого не найден — просто копирует видео без лого (graceful).
    """
    wm = _abspath(_WM_PATH)

    if not _valid_file(wm, 64):
        logger.warning("Watermark not found at %s — copying without logo", wm)
        cmd = ["ffmpeg", "-y", "-i", input_path, "-c", "copy", output_path]
        _run_ffmpeg(cmd, timeout, what="copy_no_watermark")
        return output_path

    alpha_filter = (
        f"[1:v]scale={_WM_SIZE}:-1,"
        f"format=rgba,"
        f"colorchannelmixer=aa={_WM_ALPHA}[wm];"
        f"[0:v][wm]overlay="
        f"x=W-w-{_WM_MARGIN}:y={_WM_MARGIN}[out]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", input_path,
        "-i", wm,
        "-filter_complex", alpha_filter,
        "-map", "[out]", "-map", "0:a?",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        output_path,
    ]
    _run_ffmpeg(cmd, timeout, what="burn_watermark")
    logger.info("Watermark applied: %s", output_path)
    return output_path
