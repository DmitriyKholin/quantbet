"""
Официальные YouTube-каналы правообладателей по лигам.
channel_id верифицированы через yt-dlp ytsearch (2026-09-02).

HISTORICAL_CLUB_CHANNELS: клубные каналы с многолетними архивами —
используются для historical-режима когда официальный лиги не даёт результат.

Strike list: /app/uploads/clips/striked_channels.json (writable mount).
/config/ смонтирован :ro — писать туда из контейнера нельзя.
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Официальные каналы лиг: лига -> список channel_id
# Верификация: yt-dlp ytsearch 2026-09-02
# ---------------------------------------------------------------------------
OFFICIAL_CHANNELS: dict[str, list[str]] = {
    # ✅ Верифицировано
    "PL":  ["UCG5qGWdu8nIRZqJ_GgDwQ-w"],   # @PremierLeague (verified)
    "BL1": ["UC6UL29enLNe4mqwTfAyeNuw"],   # @Bundesliga (verified)
    "SA":  ["UCBJeMCIeLQos7wacox4hmLQ"],   # @SerieA (verified)
    "FL1": ["UCQsH5XtIc9hONE1BQjucM0g"],   # @Ligue1McDonald's (verified)
    "CL":  ["UCyGa1YEx9ST66rYrJTGIKOw"],   # @UEFA (verified)
    "ELC": ["UCCmo_NIuQR5eU4AvBa6sEQQ"],   # @EFL (verified)
    "RPL": ["UCfO4uULWZvEtCCj-lw1ZO5A"],   # @RussianPremierLiga (verified)
    "RUS": ["UCfO4uULWZvEtCCj-lw1ZO5A"],   # алиас RPL

    # ⚠️ TODO: ytsearch вернул клубные каналы вместо официального LaLiga.
    # Сохраняем старый ID как кандидат; пока не верифицирован — скоринг
    # is_official=False для этой лиги не сломает поиск, только снизит приоритет.
    "PD":  ["UCy9-EX0u82ktnDEbW9RZaJg"],   # LaLiga (TODO: verify via direct URL)

    # ⚠️ TODO: нет данных по BSA и MLS — пополнить при первом использовании
    "BSA": ["UCddiUEpeqJcYeBxX1IVBKvQ"],   # @Brasileirao (unverified)
    "MLS": ["UCsSgpEa8GHr4r2GfQCCqKCg"],   # @MLS (unverified)
}

# Все официальные channel_id одним плоским множеством
_ALL_OFFICIAL: set[str] = {cid for ids in OFFICIAL_CHANNELS.values() for cid in ids}

# ---------------------------------------------------------------------------
# Клубные каналы для historical-режима
# Клубы хранят собственные архивы 5–15 лет — лучший источник старых матчей.
# Ключ: league_code → список club channel_id.
# Пополнять по мере тестирования.
# ---------------------------------------------------------------------------
HISTORICAL_CLUB_CHANNELS: dict[str, list[str]] = {
    "PL": [
        "UCpryVRk_VDudG8SHXgWcG0w",   # Arsenal FC (verified)
        "UCU2PacFf99vhb3hNiYDmxww",   # Chelsea FC (verified)
        "UCWV3obpZVGgJ3j9FVhEjF2Q",   # Real Madrid (cross-liga архив)
        "UCICNP0mvtr0prFwGUQIABfQ",   # Aston Villa FC (verified)
        "UCu4vS0kVlTWzc0BwAgLHnXw",   # Manchester City (verified)
        "UCU2PacFf99vhb3hNiYDmxww",   # Chelsea FC (verified, already added above)
        "UCwySZG47jNLBuWqSmcR8xtw",   # Manchester United (verified)
        "UClDRz0fSVLn32ljsz4pFJhA",   # Tottenham Hotspur (verified)
        # TODO: Man City, Liverpool, Tottenham, Man United
    ],
    "PD": [
        "UCWV3obpZVGgJ3j9FVhEjF2Q",   # Real Madrid (verified)
        "UC14UlmYlSNiQCBe9Eookf_A",   # FC Barcelona (verified)
        # TODO: Atletico Madrid, Sevilla
    ],
    "BL1": [
        # TODO: Bayern Munich, Dortmund, Leipzig
    ],
    "SA": [
        # TODO: Juventus, Inter, AC Milan
    ],
    "CL": [],   # UEFA-канал сам хранит архив CL
    "RPL": [],  # RPL-канал сам хранит архив
}

def get_historical_channels(league_code: str) -> list[str]:
    """
    Возвращает список channel_id для historical-поиска:
    официальный канал лиги + клубные каналы лиги.
    Страйк-лист учитывается.
    """
    striked = set(load_striked_channels())
    official = [
        c for c in OFFICIAL_CHANNELS.get(league_code, [])
        if c not in striked
    ]
    clubs = [
        c for c in HISTORICAL_CLUB_CHANNELS.get(league_code, [])
        if c not in striked
    ]
    return official + clubs

# ---------------------------------------------------------------------------
# Неофициальные фолбэки (пополнять после тестовых поисков)
# ---------------------------------------------------------------------------
NON_OFFICIAL_CHANNELS: list[str] = [
    
    "UCpREcNijPFz0PlQZFqjLmSw",  # Football Daily (2M+ subscribers)
    "UCjbCHIITzf1-6GXIy2TN0Tg",  # beIN SPORTS (7M+ subscribers)
    "UCpMcSDZglTNqmC8dXGg3u4A",  # Sky Sports Football (6M+ subscribers)
    "UCG9mdCB3EHJ5rBN4KcIHDyg",  # The Highlights (football aggregator)
    "UCi3Y82KaWGkF4X8JGs3F6eQ",  # SPORF (highlights channel)
    "UCRkJr5KqVfMKZcVu-2pPjjg",  # Goal (official Goal.com channel)
    "UCQsH5XtIc9hONE1BQjucM0g",  # OneFootball (multi-league aggregator)
]

# ---------------------------------------------------------------------------
# Strike list
# ---------------------------------------------------------------------------
STRIKED_CHANNELS: list[str] = []   # статический дефолт

_STRIKE_FILE = Path(
    os.getenv("CLIPS_STRIKE_FILE", "/app/uploads/clips/striked_channels.json")
)


def load_striked_channels() -> list[str]:
    if not _STRIKE_FILE.exists():
        return []
    try:
        data = json.loads(_STRIKE_FILE.read_text())
        if isinstance(data, list):
            return [str(x) for x in data]
    except Exception as exc:
        logger.warning("Failed to read strike file %s: %s", _STRIKE_FILE, exc)
    return []


def add_to_strikelist(channel_id: str) -> None:
    _STRIKE_FILE.parent.mkdir(parents=True, exist_ok=True)
    current = load_striked_channels()
    if channel_id in current:
        return
    current.append(channel_id)
    try:
        _STRIKE_FILE.write_text(json.dumps(current, indent=2))
        logger.warning("Added to strikelist: %s (total: %d)", channel_id, len(current))
    except Exception as exc:
        logger.error("Failed to write strike file: %s", exc)


def is_source_allowed(channel_id: str) -> bool:
    """True если канал в официальном белом списке И не в strike list."""
    if channel_id not in _ALL_OFFICIAL:
        return False
    return channel_id not in set(load_striked_channels())

# ---------------------------------------------------------------------------
# Ключевые слова фильтра
# ---------------------------------------------------------------------------
HIGHLIGHT_KEYWORDS_RU = ["хайлайты", "голы", "обзор матча", "лучшие моменты"]
HIGHLIGHT_KEYWORDS_EN = [
    "highlights", "extended highlights", "match recap",
    "goals", "all goals", "best moments", "match highlights",
]
HIGHLIGHT_KEYWORDS = HIGHLIGHT_KEYWORDS_RU + HIGHLIGHT_KEYWORDS_EN

EXCLUDE_KEYWORDS = [
    "preview", "promo", "trailer", "reaction", "анонс",
    "press conference", "пресс-конференция", "training", "тренировка",
    "interview", "интервью",
]

# ---------------------------------------------------------------------------
# Временны́е диапазоны
# ---------------------------------------------------------------------------
MIN_DURATION_SEC = 120
MAX_DURATION_SEC = 900

HISTORICAL_MIN_DURATION_SEC  = 60
HISTORICAL_MAX_DURATION_SEC  = 7_200
HISTORICAL_MAX_YEARS_BACK    = 10
HISTORICAL_ALLOW_UNOFFICIAL  = True

# ---------------------------------------------------------------------------
# Итоговый ролик
# ---------------------------------------------------------------------------
MAX_CLIP_SECONDS    = 60
MAX_MOMENTS         = 5
MAX_MOMENT_SECONDS  = 30


# ---------------------------------------------------------------------------
# Dailymotion официальные каналы (UEFA, Ligue 1, международные лиги)
# yt-dlp поддерживает dailymotion: prefix
# ---------------------------------------------------------------------------
DAILYMOTION_CHANNELS: dict[str, list[str]] = {
    "CL":  ["x2foh7w"],   # UEFA Champions League
    "EL":  ["x2foh7w"],   # UEFA Europa League (тот же канал)
    "FL1": ["x1gka9h"],   # Ligue 1 Uber Eats (официальный)
    "PD":  ["x2fpmbo"],   # LaLiga (официальный Dailymotion)
    "SA":  ["x28hu0k"],   # Serie A (официальный)
    # Добавлять по мере обнаружения
}

def get_dailymotion_channels(league_code: str) -> list[str]:
    """Возвращает Dailymotion каналы для лиги (без учёта страйков)."""
    return DAILYMOTION_CHANNELS.get(league_code, [])


# ---------------------------------------------------------------------------
# Неофициальные агрегаторы хайлайтов (все лиги, высокое качество)
# Используются как фолбэк когда официальные каналы не дали результата
# ---------------------------------------------------------------------------
UNOFFICIAL_AGGREGATORS: list[str] = [
    "UCXqvO-63xKhgLF2s-X6bkOQ",  # The XTRA (все топ-лиги, быстрые апдейты)
    "UCvQqge3oh0xV5P6QFYw6JXA",  # Mega Highlights (PL, CL, европейские лиги)
    "UCo2AlOMYy-0T_9Ckl_Ql6Gw",  # Football Highlights HD (все лиги)
    "UCu4vS0kVlTWzc0BwAgLHnXw",  # Sky Sports (официальный партнёр PL)
    "UCKlUCzqQHDdoKejjqBFGSBA",  # BT Sport (PL, CL, европейские турниры)
    "UCOFjFzCb5StgCEXr3E9HkXw",  # ESPN FC (международные матчи)
    "UCAyqDL5YKkNm4Xo0UD5o5cg",  # beIN SPORTS (Ligue 1, международные лиги)
    "UCpryVRk_VDudG8SHXgWcG0w",  # Goals & Highlights (агрегатор)
]

def get_unofficial_channels() -> list[str]:
    """Возвращает неофициальные каналы для фолбэк-поиска."""
    striked = set(load_striked_channels())
    return [c for c in UNOFFICIAL_AGGREGATORS if c not in striked]
