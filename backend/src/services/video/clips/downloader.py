"""
QuantBet Clips — загрузчик хайлайтов через yt-dlp (Python API).

Два режима поиска:
  recent     — свежий матч (≤7 дней): приоритет официальным каналам лиги.
  historical — исторический матч: дата в запросе, расширенный диапазон
               длительности, неофициальные каналы как фолбэк.

Никакого docker-in-docker: yt-dlp вызывается как библиотека внутри образа API.
"""
from __future__ import annotations

import logging
import math
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yt_dlp

from .sources import (
    get_dailymotion_channels,
    get_unofficial_channels,
    EXCLUDE_KEYWORDS,
    HIGHLIGHT_KEYWORDS,
    HISTORICAL_ALLOW_UNOFFICIAL,
    HISTORICAL_MAX_DURATION_SEC,
    HISTORICAL_MAX_YEARS_BACK,
    HISTORICAL_MIN_DURATION_SEC,
    MAX_DURATION_SEC,
    MIN_DURATION_SEC,
    NON_OFFICIAL_CHANNELS,
    OFFICIAL_CHANNELS,
    STRIKED_CHANNELS,
    get_historical_channels,
)

logger = logging.getLogger(__name__)

UPLOADS_ROOT = Path(os.getenv("UPLOADS_ROOT", "/app/uploads"))
RAW_DIR = UPLOADS_ROOT / "clips" / "raw"

MAX_FILE_BYTES = 500 * 1_024 * 1_024  # 500 МБ жёсткий лимит
SEARCH_N = 10                          # сколько результатов из ytsearch
MAX_HEIGHT = 720                       # 720p достаточно для Shorts/Reels


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class MatchInfo:
    match_id: int
    home_team: str
    away_team: str
    league_code: str
    match_date: str   # ISO-8601, напр. "2026-09-02T18:45:00+00:00"


@dataclass
class VideoCandidate:
    url: str
    title: str
    channel_id: str
    channel: str
    duration: int     # секунды
    upload_date: str  # YYYYMMDD из yt-dlp
    is_official: bool
    view_count: int = 0
    score: float = 0.0


# ---------------------------------------------------------------------------
# Внутренние хелперы
# ---------------------------------------------------------------------------

def _official_ids(league_code: str) -> set[str]:
    return set(OFFICIAL_CHANNELS.get(league_code, [])) - set(STRIKED_CHANNELS)


def _all_allowed_ids(league_code: str) -> set[str]:
    """Официальные + клубные + неофициальные (для historical-режима)."""
    historical = set(get_historical_channels(league_code))
    unofficial = set(NON_OFFICIAL_CHANNELS) - set(STRIKED_CHANNELS)
    return historical | unofficial


def _score(candidate: VideoCandidate, match: MatchInfo) -> float:
    title_l = candidate.title.lower()
    home_l = match.home_team.lower()
    away_l = match.away_team.lower()
    score = 0.0

    if candidate.is_official:
        score += 10.0

    if home_l in title_l or away_l in title_l:
        score += 3.0
    if home_l in title_l and away_l in title_l:
        score += 3.0

    if any(kw in title_l for kw in HIGHLIGHT_KEYWORDS):
        score += 2.0

    if candidate.view_count > 0:
        score += math.log10(candidate.view_count) * 0.3

    return score


def _build_query(match: MatchInfo, mode: Literal["recent", "historical"]) -> str:
    date = match.match_date[:10]  # YYYY-MM-DD
    home = match.home_team
    away = match.away_team
    if mode == "recent":
        return f"{home} {away} highlights"
    else:
        year = date[:4]
        return f"{home} {away} highlights {date} {year}"


def _parse(
    entries: list[dict],
    league_code: str,
    min_dur: int,
    max_dur: int,
    official_only: bool,
) -> list[VideoCandidate]:
    official_ids = _official_ids(league_code)
    allowed_ids = _all_allowed_ids(league_code) if not official_only else official_ids

    candidates: list[VideoCandidate] = []
    for e in entries:
        if not e or e.get("_type") == "playlist":
            continue

        title = e.get("title", "")
        dur = e.get("duration") or 0
        channel_id = e.get("channel_id", "")
        title_l = title.lower()

        if not (min_dur <= dur <= max_dur):
            continue
        if any(kw in title_l for kw in EXCLUDE_KEYWORDS):
            continue
        if not any(kw in title_l for kw in HIGHLIGHT_KEYWORDS):
            continue

        url = e.get("webpage_url") or e.get("url", "")
        if not url:
            continue

        candidates.append(VideoCandidate(
            url=url,
            title=title,
            channel_id=channel_id,
            channel=e.get("channel") or e.get("uploader", ""),
            duration=dur,
            upload_date=e.get("upload_date", ""),
            is_official=channel_id in official_ids,
            view_count=e.get("view_count") or 0,
        ))

    return candidates


# ---------------------------------------------------------------------------
# Публичный API
# ---------------------------------------------------------------------------

def search_highlights(
    match: MatchInfo,
    mode: Literal["recent", "historical"] = "recent",
) -> VideoCandidate | None:
    """
    Ищет хайлайт через yt-dlp без скачивания.

    recent:     официальные каналы приоритетны, если нет — берём клубные/неофициальные.
    historical: официальные приоритетны, если нет — берём неофициальные
                (HISTORICAL_ALLOW_UNOFFICIAL=True в sources.py).
    """
    query = _build_query(match, mode)
    search_str = f"ytsearch{SEARCH_N}:{query}"

    min_dur = MIN_DURATION_SEC if mode == "recent" else HISTORICAL_MIN_DURATION_SEC
    max_dur = MAX_DURATION_SEC if mode == "recent" else HISTORICAL_MAX_DURATION_SEC

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            result = ydl.extract_info(search_str, download=False)
    except Exception as exc:
        logger.error("yt-dlp search error for match %s: %s", match.match_id, exc)
        return None

    entries = (result or {}).get("entries", [])
    candidates = _parse(entries, match.league_code, min_dur, max_dur, official_only=False)

    # Фолбэк на Dailymotion если YouTube не дал результатов
    if not candidates:
        dm_channels = get_dailymotion_channels(match.league_code)
        if dm_channels:
            logger.info("YouTube пуст, пробуем Dailymotion для match=%s", match.match_id)
            for ch_id in dm_channels:
                dm_query = f"https://www.dailymotion.com/{ch_id}/videos?search={query.replace(' ', '+')}"
                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        dm_result = ydl.extract_info(dm_query, download=False)
                    dm_entries = (dm_result or {}).get("entries", [])
                    candidates.extend(_parse(dm_entries, match.league_code, min_dur, max_dur, official_only=False))
                except Exception as e:
                    logger.warning("Dailymotion search failed ch=%s: %s", ch_id, e)
    
    # Последний фолбэк: неофициальные агрегаторы (если режим разрешает)
    if not candidates and (mode == "recent" or HISTORICAL_ALLOW_UNOFFICIAL):
        unofficial = get_unofficial_channels()
        if unofficial:
            logger.info("Официальные источники пусты, пробуем unofficial для match=%s", match.match_id)
            # Ограниченный поиск по топ-3 агрегаторам
            for ch_id in unofficial[:3]:
                search_unofficial = f"ytsearch{SEARCH_N // 2}:{query} {ch_id}"
                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        unoff_result = ydl.extract_info(search_unofficial, download=False)
                    unoff_entries = (unoff_result or {}).get("entries", [])
                    candidates.extend(_parse(unoff_entries, match.league_code, min_dur, max_dur, official_only=False))
                except Exception as e:
                    logger.warning("Unofficial search failed ch=%s: %s", ch_id, e)
    
    if not candidates:
        logger.info("No candidates for match %s (query=%r)", match.match_id, query)
        return None

    for c in candidates:
        c.score = _score(c, match)
    candidates.sort(key=lambda c: c.score, reverse=True)

    official = [c for c in candidates if c.is_official]
    if official:
        logger.info(
            "Official candidate found: match=%s title=%r score=%.1f",
            match.match_id, official[0].title, official[0].score,
        )
        return official[0]

    # Разрешаем неофициальные каналы если нет официальных (клубные каналы тоже валидны)
    allow_unofficial = (mode == "historical" and HISTORICAL_ALLOW_UNOFFICIAL) or (mode == "recent" and not official)
    if allow_unofficial and candidates:
        logger.info(
            "No official, using unofficial: match=%s title=%r score=%.1f",
            match.match_id, candidates[0].title, candidates[0].score,
        )
        return candidates[0]

    logger.info("No official candidate for match %s, unofficial not allowed", match.match_id)
    return None


def download(candidate: VideoCandidate, match_id: int) -> Path | None:
    """
    Скачивает хайлайт в uploads/clips/raw/{match_id}.mp4.

    Лимит 500 МБ, макс 720p, однопоточно (не нагружаем сервер).
    Возвращает Path или None при ошибке.
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RAW_DIR / f"{match_id}.mp4"

    if out_path.exists():
        logger.info("Raw clip already cached: %s", out_path)
        return out_path

    # outtmpl без суффикса — yt-dlp сам добавит .mp4 после merge
    tmpl = str(RAW_DIR / f"{match_id}")

    ydl_opts = {
        "outtmpl": tmpl,
        "format": (
            f"bestvideo[height<={MAX_HEIGHT}][ext=mp4]"
            f"+bestaudio[ext=m4a]"
            f"/best[height<={MAX_HEIGHT}][ext=mp4]"
            f"/best[height<={MAX_HEIGHT}]"
        ),
        "merge_output_format": "mp4",
        "quiet": True,
        "no_warnings": True,
        "max_filesize": MAX_FILE_BYTES,
        "concurrent_fragment_downloads": 1,  # CPU-friendly
        "retries": 3,
        "fragment_retries": 3,
        "postprocessors": [{"key": "FFmpegVideoConvertor", "preferedformat": "mp4"}],
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([candidate.url])
    except yt_dlp.utils.DownloadError as exc:
        logger.error("Download error match %s: %s", match_id, exc)
        _cleanup_partial(out_path)
        return None
    except Exception as exc:
        logger.error("Unexpected download error match %s: %s", match_id, exc)
        _cleanup_partial(out_path)
        return None

    actual = _find_output(out_path)
    if actual is None:
        logger.error("Output file missing after download, match %s", match_id)
        return None

    if actual != out_path:
        actual.rename(out_path)

    size_mb = out_path.stat().st_size / 1e6
    logger.info("Downloaded: %s (%.1f MB)", out_path, size_mb)
    return out_path


def validate(path: Path) -> bool:
    """Проверяет целостность mp4 через ffprobe. True = файл с видеодорожкой."""
    if not path.exists() or path.stat().st_size < 10_000:
        return False
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=codec_type",
        "-of", "csv=p=0",
        str(path),
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return r.returncode == 0 and "video" in r.stdout
    except Exception as exc:
        logger.error("ffprobe validation failed %s: %s", path, exc)
        return False


# ---------------------------------------------------------------------------
# Приватные утилиты
# ---------------------------------------------------------------------------

def _find_output(expected: Path) -> Path | None:
    """yt-dlp иногда пишет файл без суффикса или с другим именем."""
    if expected.exists():
        return expected
    without_ext = expected.with_suffix("")
    if without_ext.exists():
        return without_ext
    for p in expected.parent.glob(f"{expected.stem}.*"):
        return p
    return None


def _cleanup_partial(path: Path) -> None:
    for p in [path, path.with_suffix(".part"), path.with_suffix("")]:
        if p.exists():
            try:
                p.unlink()
            except OSError:
                pass
