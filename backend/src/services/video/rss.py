"""
services/video/rss.py — Источники тем для видео-фабрики, РЕЖИМ B ("от новостей").

Спорт-RSS -> заголовки -> "горячие темы дня" для script_gen (Фаза 2).

ВАЖНО (архитектура): зависит от feedparser, который установлен в образе SCHEDULER
(api собирается отдельным путём и feedparser не содержит). Поэтому этот модуль
вызывается ТОЛЬКО из scheduler-контекста (фоновая добыча тем по расписанию).

НЕ анализируем чужой контент и НЕ переливаем его — берём лишь ЗАГОЛОВОК как
"повод/тему", которую наш LLM раскроет своими словами на наших данных.
READ-ONLY (сеть на чтение), без записи в БД.
"""
from __future__ import annotations

import re
import time
from typing import Optional

from src.utils.time_utils import utc_now
from src.utils.logger import logger

# Спорт-RSS по умолчанию. Список-константа (таблицы Sources в проекте нет —
# для 2-3 фидов это оверинжиниринг). Позже при желании вынесем в config/админку.
DEFAULT_FEEDS: list[str] = [
    "https://www.theguardian.com/football/rss",
    "https://feeds.bbci.co.uk/sport/football/rss.xml",
    "https://www.skysports.com/rss/12040",  # Sky Sports Football
]

# Ограничители, чтобы фоновая задача не зависала и не тянула мусор.
_HTTP_TIMEOUT_SEC = 10
_MIN_TITLE_LEN = 12          # отсекаем куцые/битые заголовки
_MAX_TITLE_LEN = 220         # отсекаем аномалии
_DROP_PATTERNS = re.compile(  # явный служебный мусор в заголовках
    r"(live blog|as it happened|video:|watch:|quiz:|podcast)",
    re.IGNORECASE,
)


def _clean_title(raw: Optional[str]) -> Optional[str]:
    """Нормализуем заголовок; None если не годится в тему."""
    if not raw:
        return None
    t = re.sub(r"\s+", " ", str(raw)).strip()
    if len(t) < _MIN_TITLE_LEN or len(t) > _MAX_TITLE_LEN:
        return None
    if _DROP_PATTERNS.search(t):
        return None
    return t


def _parse_one_feed(url: str, per_feed_limit: int) -> list[dict]:
    """
    Парсит один фид. Любая ошибка/пустота -> []. Никогда не роняет вызывающего.
    feedparser сам не поддерживает timeout напрямую, поэтому тянем через
    urllib с таймаутом, а feedparser разбирает готовые байты.
    """
    import feedparser  # локальный импорт: доступен только в scheduler-образе

    try:
        import urllib.request

        req = urllib.request.Request(
            url, headers={"User-Agent": "QuantBetBot/1.0 (topic-feed)"}
        )
        with urllib.request.urlopen(req, timeout=_HTTP_TIMEOUT_SEC) as resp:
            data = resp.read()
    except Exception as e:
        logger.warning(f"video/rss: не удалось скачать фид {url}: {e}")
        return []

    try:
        parsed = feedparser.parse(data)
    except Exception as e:
        logger.warning(f"video/rss: не удалось распарсить фид {url}: {e}")
        return []

    items: list[dict] = []
    for entry in getattr(parsed, "entries", [])[: per_feed_limit * 3]:
        title = _clean_title(getattr(entry, "title", None))
        if not title:
            continue
        # published_parsed -> ISO (для сорта свежести), если есть.
        published_iso: Optional[str] = None
        pp = getattr(entry, "published_parsed", None)
        if pp:
            try:
                published_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", pp)
            except Exception:
                published_iso = None
        items.append(
            {
                "title": title,
                "link": getattr(entry, "link", None),
                "published": published_iso,
                "feed": url,
            }
        )
        if len(items) >= per_feed_limit:
            break
    return items


def fetch_topics_from_rss(
    feeds: Optional[list[str]] = None,
    per_feed_limit: int = 5,
    total_limit: int = 10,
) -> dict:
    """
    РЕЖИМ B: собирает "горячие темы" из спорт-RSS.

    Возвращает ту же структуру темы, что fetch_top_value_matches (единообразие
    для script_gen): topic_type/mode/generated_at/count/items.

    Дедуп по нормализованному заголовку (регистронезависимо). Сорт по свежести
    (published desc, None в конце). Битые/пустые фиды молча пропускаются.
    """
    use_feeds = feeds if feeds else DEFAULT_FEEDS

    collected: list[dict] = []
    for url in use_feeds:
        collected.extend(_parse_one_feed(url, per_feed_limit=per_feed_limit))

    # Дедуп по нижнему регистру заголовка (разные фиды дублируют одни новости).
    seen: set[str] = set()
    deduped: list[dict] = []
    for it in collected:
        key = it["title"].lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(it)

    # Сорт по свежести: есть published -> раньше; None -> в конец.
    deduped.sort(key=lambda x: (x["published"] is None, x["published"] or ""), reverse=False)
    # reverse=False + None-в-конец через кортеж: свежие (большая дата) должны быть выше,
    # поэтому отдельно переворачиваем те, у кого дата есть.
    with_date = [x for x in deduped if x["published"] is not None]
    without_date = [x for x in deduped if x["published"] is None]
    with_date.sort(key=lambda x: x["published"], reverse=True)
    ordered = with_date + without_date

    items = ordered[:total_limit]

    if not items:
        logger.info("video/rss.fetch_topics_from_rss: ни одной темы (все фиды пусты/битые).")

    return {
        "topic_type": "rss_hot_topics",
        "mode": "B",
        "generated_at": utc_now().isoformat(),
        "count": len(items),
        "items": items,
    }
