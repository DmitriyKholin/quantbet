"""
QuantBet Clips — Multi-source downloader (расширение downloader.py).

Добавляет поддержку:
  - Vimeo
  - Dailymotion
  - Direct URLs (.mp4, .mkv)
  - Локальные файлы (загруженные через UI)

Архитектура:
  1. detect_source(url) → "youtube" | "vimeo" | "dailymotion" | "direct" | "local"
  2. download_from_source(url, source_type, ...) → Path
  
Интеграция: функции импортируются в downloader.py, логика поиска остаётся там.
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Literal, Optional
from urllib.parse import urlparse

import yt_dlp

logger = logging.getLogger(__name__)

SourceType = Literal["youtube", "vimeo", "dailymotion", "direct", "local"]

UPLOADS_ROOT = Path(os.getenv("UPLOADS_ROOT", "/app/uploads"))
RAW_DIR = UPLOADS_ROOT / "clips" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_BYTES = 500 * 1_024 * 1_024  # 500 МБ
MAX_HEIGHT = 720

# ---------------------------------------------------------------------------
# Детекция источника
# ---------------------------------------------------------------------------

def detect_source(url: str) -> SourceType:
    """Определяет тип источника по URL."""
    url_lower = url.lower()
    parsed = urlparse(url)
    
    # Локальный файл
    if parsed.scheme in ("", "file") or url.startswith("/"):
        return "local"
    
    # YouTube
    if "youtube.com" in parsed.netloc or "youtu.be" in parsed.netloc:
        return "youtube"
    
    # Vimeo
    if "vimeo.com" in parsed.netloc:
        return "vimeo"
    
    # Dailymotion
    if "dailymotion.com" in parsed.netloc or "dai.ly" in parsed.netloc:
        return "dailymotion"
    
    # Direct video URL (по расширению)
    if url_lower.endswith((".mp4", ".mkv", ".avi", ".mov", ".webm")):
        return "direct"
    
    # Дефолт: пробуем как YouTube (yt-dlp универсален)
    return "youtube"

# ---------------------------------------------------------------------------
# YouTube (уже есть в downloader.py, просто экспортируем интерфейс)
# ---------------------------------------------------------------------------

def download_youtube(url: str, match_id: int) -> Optional[Path]:
    """Скачивает с YouTube через yt-dlp (оригинальная логика)."""
    out_template = str(RAW_DIR / f"match_{match_id}_%(id)s.%(ext)s")
    
    ydl_opts = {
        "format": f"bestvideo[height<={MAX_HEIGHT}]+bestaudio/best[height<={MAX_HEIGHT}]",
        "outtmpl": out_template,
        "quiet": False,
        "no_warnings": False,
        "merge_output_format": "mp4",
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info:
                logger.error("yt-dlp: no info extracted from %s", url)
                return None
            
            filename = ydl.prepare_filename(info)
            path = Path(filename)
            
            if not path.exists():
                logger.error("yt-dlp: file not found after download: %s", path)
                return None
            
            if path.stat().st_size > MAX_FILE_BYTES:
                logger.warning("File too large (%d bytes), removing", path.stat().st_size)
                path.unlink()
                return None
            
            logger.info("Downloaded YouTube: %s (%d bytes)", path.name, path.stat().st_size)
            return path
            
    except Exception as exc:
        logger.exception("YouTube download failed: %s", exc)
        return None

# ---------------------------------------------------------------------------
# Vimeo
# ---------------------------------------------------------------------------

def download_vimeo(url: str, match_id: int) -> Optional[Path]:
    """Скачивает с Vimeo через yt-dlp."""
    out_template = str(RAW_DIR / f"match_{match_id}_vimeo_%(id)s.%(ext)s")
    
    ydl_opts = {
        "format": f"bestvideo[height<={MAX_HEIGHT}]+bestaudio/best[height<={MAX_HEIGHT}]",
        "outtmpl": out_template,
        "quiet": False,
        "merge_output_format": "mp4",
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info:
                return None
            
            filename = ydl.prepare_filename(info)
            path = Path(filename)
            
            if not path.exists() or path.stat().st_size > MAX_FILE_BYTES:
                if path.exists():
                    path.unlink()
                return None
            
            logger.info("Downloaded Vimeo: %s", path.name)
            return path
            
    except Exception as exc:
        logger.exception("Vimeo download failed: %s", exc)
        return None

# ---------------------------------------------------------------------------
# Dailymotion
# ---------------------------------------------------------------------------

def download_dailymotion(url: str, match_id: int) -> Optional[Path]:
    """Скачивает с Dailymotion через yt-dlp."""
    out_template = str(RAW_DIR / f"match_{match_id}_dm_%(id)s.%(ext)s")
    
    ydl_opts = {
        "format": f"bestvideo[height<={MAX_HEIGHT}]+bestaudio/best[height<={MAX_HEIGHT}]",
        "outtmpl": out_template,
        "quiet": False,
        "merge_output_format": "mp4",
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info:
                return None
            
            filename = ydl.prepare_filename(info)
            path = Path(filename)
            
            if not path.exists() or path.stat().st_size > MAX_FILE_BYTES:
                if path.exists():
                    path.unlink()
                return None
            
            logger.info("Downloaded Dailymotion: %s", path.name)
            return path
            
    except Exception as exc:
        logger.exception("Dailymotion download failed: %s", exc)
        return None

# ---------------------------------------------------------------------------
# Direct URL
# ---------------------------------------------------------------------------

def download_direct(url: str, match_id: int) -> Optional[Path]:
    """Скачивает прямую ссылку на видео через curl."""
    ext = url.split(".")[-1].lower()
    if ext not in ("mp4", "mkv", "avi", "mov", "webm"):
        ext = "mp4"
    
    out_path = RAW_DIR / f"match_{match_id}_direct.{ext}"
    
    try:
        # curl с follow redirects и timeout
        subprocess.run(
            [
                "curl", "-L", "-o", str(out_path),
                "--max-time", "600",
                "--max-filesize", str(MAX_FILE_BYTES),
                url,
            ],
            check=True,
            timeout=620,
        )
        
        if not out_path.exists() or out_path.stat().st_size < 1024:
            logger.error("Direct download failed or file too small")
            if out_path.exists():
                out_path.unlink()
            return None
        
        logger.info("Downloaded direct: %s (%d bytes)", out_path.name, out_path.stat().st_size)
        return out_path
        
    except Exception as exc:
        logger.exception("Direct download failed: %s", exc)
        if out_path.exists():
            out_path.unlink()
        return None

# ---------------------------------------------------------------------------
# Локальный файл
# ---------------------------------------------------------------------------

def copy_local(file_path: str, match_id: int) -> Optional[Path]:
    """Копирует локальный файл в RAW_DIR."""
    src = Path(file_path)
    
    if not src.exists():
        logger.error("Local file not found: %s", file_path)
        return None
    
    if src.stat().st_size > MAX_FILE_BYTES:
        logger.error("Local file too large: %d bytes", src.stat().st_size)
        return None
    
    ext = src.suffix or ".mp4"
    dst = RAW_DIR / f"match_{match_id}_local{ext}"
    
    try:
        shutil.copy2(src, dst)
        logger.info("Copied local file: %s → %s", src.name, dst.name)
        return dst
    except Exception as exc:
        logger.exception("Failed to copy local file: %s", exc)
        return None

# ---------------------------------------------------------------------------
# Универсальный интерфейс
# ---------------------------------------------------------------------------

def download_from_source(
    url: str,
    source_type: SourceType,
    match_id: int,
) -> Optional[Path]:
    """
    Универсальная функция скачивания из любого источника.
    
    Args:
        url: URL или путь к файлу
        source_type: результат detect_source()
        match_id: ID матча для именования файла
    
    Returns:
        Path к скачанному файлу или None
    """
    logger.info("Downloading from %s: %s", source_type, url)
    
    if source_type == "youtube":
        return download_youtube(url, match_id)
    elif source_type == "vimeo":
        return download_vimeo(url, match_id)
    elif source_type == "dailymotion":
        return download_dailymotion(url, match_id)
    elif source_type == "direct":
        return download_direct(url, match_id)
    elif source_type == "local":
        return copy_local(url, match_id)
    else:
        logger.error("Unknown source type: %s", source_type)
        return None
