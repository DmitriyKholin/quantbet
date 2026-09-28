from __future__ import annotations

import html
import json
import logging
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from email.utils import parsedate_to_datetime
from typing import Any

logger = logging.getLogger("championat_news")

_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}
CACHE_TTL_SECONDS = 15 * 60

ALIASES_PATH = Path(__file__).resolve().parents[1] / "data" / "team_aliases_ru.json"
_TEAM_ALIASES_CACHE: dict[str, list[str]] | None = None


def _load_team_aliases() -> dict[str, list[str]]:
    global _TEAM_ALIASES_CACHE

    if _TEAM_ALIASES_CACHE is not None:
        return _TEAM_ALIASES_CACHE

    try:
        if ALIASES_PATH.exists():
            raw = json.loads(ALIASES_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                _TEAM_ALIASES_CACHE = {
                    _norm(str(k)): [_norm(str(x)) for x in (v or []) if str(x).strip()]
                    for k, v in raw.items()
                    if isinstance(v, list)
                }
                return _TEAM_ALIASES_CACHE
    except Exception as e:
        logger.warning("Failed to load Championat aliases | path=%s | err=%s", ALIASES_PATH, e)

    _TEAM_ALIASES_CACHE = {}
    return _TEAM_ALIASES_CACHE


def _strip_team_noise(name: str) -> str:
    value = _norm(name)
    # Common legal/sport suffixes. Keep conservative: do not remove meaningful city names.
    value = re.sub(r"\b(fc|cf|afc|sc|ac|club|football club|фк|клуб)\b", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


# RSS URLs can change, so we try several known/common variants.
CHAMPIONAT_RSS_CANDIDATES = [
    "https://www.championat.com/rss/news/football/",
    "https://www.championat.com/rss/news/football.xml",
    "https://www.championat.com/football/_rss.html",
    "https://www.championat.com/news/football/_rss.html",
]

FOOTBALL_KEYWORDS = [
    "футбол",
    "лига чемпионов",
    "лч",
    "премьер-лига",
    "бундеслига",
    "ла лига",
    "серия а",
    "лига 1",
]

TEAM_ALIASES = {
    "Paris Saint-Germain FC": ["psg", "псж", "пари сен-жермен", "paris saint-germain", "парижский сен-жермен"],
    "Paris Saint-Germain": ["psg", "псж", "пари сен-жермен", "paris saint-germain", "парижский сен-жермен"],
    "PSG": ["psg", "псж", "пари сен-жермен", "paris saint-germain"],

    "FC Bayern München": ["бавария", "bayern", "мюнхенская бавария", "fc bayern", "bayern munich"],
    "Bayern Munich": ["бавария", "bayern", "мюнхенская бавария", "fc bayern", "bayern munich"],
    "Bayern": ["бавария", "bayern", "мюнхенская бавария"],

    "Real Madrid": ["реал", "реал мадрид", "real madrid"],
    "Barcelona": ["барселона", "barcelona", "барса"],
    "Manchester City": ["манчестер сити", "manchester city", "ман сити", "city"],
    "Arsenal": ["арсенал", "arsenal"],
    "Liverpool": ["ливерпуль", "liverpool"],
    "Chelsea": ["челси", "chelsea"],
    "Manchester United": ["манчестер юнайтед", "manchester united", "ман юнайтед", "мю"],
    "Borussia Dortmund": ["боруссия дортмунд", "дортмунд", "borussia dortmund", "bvb"],
    "Bayer Leverkusen": ["байер", "байер леверкузен", "bayer leverkusen", "leverkusen"],
}

INJURY_NEWS_KEYWORDS = [
    "травм",
    "поврежден",
    "повреждён",
    "не сыграет",
    "пропустит",
    "выбыл",
    "дисквалификац",
    "дисквалифицирован",
    "отстран",
    "состав",
    "заявка",
    "восстанов",
    "под вопросом",
    "главный тренер",
    "тренер",
]


def _norm(text: str | None) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("ё", "е")
    text = re.sub(r"\s+", " ", text)
    return text.strip().lower()


def _aliases(team: str | None) -> list[str]:
    """
    Универсальные алиасы:
    - исходное имя;
    - очищенное имя без FC/club;
    - токены длиной >= 5;
    - алиасы из backend/src/data/team_aliases_ru.json.

    Для русскоязычных источников идеального автоматического перевода названий нет,
    поэтому JSON-словарь является основным расширяемым механизмом для клубов,
    где русское название сильно отличается от латинского.
    """
    if not team:
        return []

    base = _norm(team)
    stripped = _strip_team_noise(base)

    aliases = {base, stripped}

    alias_map = _load_team_aliases()

    # Exact key.
    aliases.update(alias_map.get(base, []))
    aliases.update(alias_map.get(stripped, []))

    # If input equals one of aliases in JSON, include the whole group.
    for key, vals in alias_map.items():
        if base == key or stripped == key or base in vals or stripped in vals:
            aliases.add(key)
            aliases.update(vals)

    # Dynamic fallback tokens for any club.
    for value in list(aliases):
        for part in re.split(r"[\s/|,()\-._]+", value):
            part = part.strip()
            if len(part) >= 5:
                aliases.add(part)

    # Remove dangerous/generic tokens.
    stop = {
        "football",
        "club",
        "город",
        "united",
        "sporting",
        "athletic",
        "real",
        "city",
    }

    cleaned = []
    for a in aliases:
        a = _norm(a)
        if not a or a in stop:
            continue
        if len(a) < 3:
            continue
        cleaned.append(a)

    # Longer aliases first to reduce accidental partial matches.
    return sorted(set(cleaned), key=len, reverse=True)


def _parse_dt(value: str | None) -> str | None:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return None


def _fetch_url(url: str, timeout: int = 8) -> bytes | None:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "QuantBetBot/1.0 (+football analytics; contact: admin)",
            "Accept": "application/rss+xml, application/xml, text/xml, */*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            if status >= 400:
                return None
            return resp.read(2_000_000)
    except Exception as e:
        logger.info("Championat fetch failed | url=%s | err=%s", url, e)
        return None


def _parse_rss(xml_bytes: bytes, source_url: str) -> list[dict[str, Any]]:
    try:
        root = ET.fromstring(xml_bytes)
    except Exception as e:
        logger.info("Championat RSS parse failed | url=%s | err=%s", source_url, e)
        return []

    items = []
    for item in root.findall(".//item"):
        title = item.findtext("title") or ""
        link = item.findtext("link") or ""
        desc = item.findtext("description") or ""
        pub_date = item.findtext("pubDate") or item.findtext("date")

        title_clean = html.unescape(re.sub(r"<[^>]+>", " ", title)).strip()
        desc_clean = html.unescape(re.sub(r"<[^>]+>", " ", desc)).strip()

        if not title_clean or not link:
            continue

        items.append(
            {
                "title": title_clean,
                "description": desc_clean[:500],
                "url": link.strip(),
                "source": "Championat",
                "source_domain": "championat.com",
                "published_at": _parse_dt(pub_date),
                "source_url": source_url,
            }
        )

    return items


def _load_championat_feed() -> list[dict[str, Any]]:
    cache_key = "championat_football_rss"
    now = time.time()

    cached = _CACHE.get(cache_key)
    if cached and now - cached[0] < CACHE_TTL_SECONDS:
        return cached[1]

    all_items: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for url in CHAMPIONAT_RSS_CANDIDATES:
        xml_bytes = _fetch_url(url)
        if not xml_bytes:
            continue

        items = _parse_rss(xml_bytes, url)
        if not items:
            continue

        for item in items:
            item_url = item.get("url")
            if not item_url or item_url in seen_urls:
                continue
            seen_urls.add(item_url)
            all_items.append(item)

        # If one working feed gives enough data, no need to hit all variants.
        if len(all_items) >= 30:
            break

    _CACHE[cache_key] = (now, all_items)
    logger.info("Championat feed loaded | articles=%s", len(all_items))
    return all_items




def _has_cyrillic(value: str) -> bool:
    return bool(re.search(r"[а-яА-ЯёЁ]", value or ""))


def _preferred_search_aliases(team: str | None, limit: int = 4) -> list[str]:
    """
    Prefer short Cyrillic aliases for Championat search, but keep English fallback.
    """
    aliases = _aliases(team)
    if not aliases:
        return []

    cyr = []
    latin = []

    for a in aliases:
        a = _norm(a)
        if not a:
            continue
        if len(a) > 35:
            continue
        if _has_cyrillic(a):
            cyr.append(a)
        else:
            latin.append(a)

    # Shorter Cyrillic aliases like "псж", "бавария" are often best for Championat search.
    cyr = sorted(set(cyr), key=lambda x: (len(x), x))
    latin = sorted(set(latin), key=lambda x: (len(x), x))

    result = []
    for item in cyr + latin:
        if item not in result:
            result.append(item)

    return result[:limit]


def _clean_html_text(raw_html: str) -> str:
    value = raw_html or ""
    value = re.sub(r"(?is)<script[^>]*>.*?</script>", " ", value)
    value = re.sub(r"(?is)<style[^>]*>.*?</style>", " ", value)
    value = re.sub(r"(?is)<noscript[^>]*>.*?</noscript>", " ", value)
    value = re.sub(r"(?is)<[^>]+>", " ", value)
    value = html.unescape(value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def _extract_title_from_html(raw_html: str) -> str:
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw_html or "")
    if not m:
        return ""
    return _clean_html_text(m.group(1))


def _extract_meta_description(raw_html: str) -> str:
    patterns = [
        r'(?is)<meta[^>]+name=["\\\']description["\\\'][^>]+content=["\\\'](.*?)["\\\']',
        r'(?is)<meta[^>]+content=["\\\'](.*?)["\\\'][^>]+name=["\\\']description["\\\']',
        r'(?is)<meta[^>]+property=["\\\']og:description["\\\'][^>]+content=["\\\'](.*?)["\\\']',
        r'(?is)<meta[^>]+content=["\\\'](.*?)["\\\'][^>]+property=["\\\']og:description["\\\']',
    ]
    for pattern in patterns:
        m = re.search(pattern, raw_html or "")
        if m:
            return _clean_html_text(m.group(1))
    return ""


def _extract_relevant_snippet(text: str, max_len: int = 700) -> str:
    if not text:
        return ""

    low = text.lower().replace("ё", "е")

    keywords = [
        "травм",
        "поврежден",
        "поврежд",
        "не сыграет",
        "пропустит",
        "выбыл",
        "дисквалификац",
        "дисквалифицирован",
        "отстран",
        "состав",
        "заявка",
        "восстанов",
        "под вопросом",
        "главный тренер",
        "тренер",
        "injury",
        "injured",
        "suspension",
        "suspended",
        "lineup",
        "squad",
        "team news",
    ]

    positions = [low.find(k) for k in keywords if low.find(k) >= 0]
    if not positions:
        return text[:max_len].strip()

    pos = min(positions)
    start = max(0, pos - 280)
    end = min(len(text), pos + 420)

    snippet = text[start:end].strip()
    snippet = re.sub(r"\s+", " ", snippet)

    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."

    return snippet[:max_len].strip()


def _extract_championat_links(raw_html: str) -> list[str]:
    links = []
    seen = set()

    for href in re.findall(r'href=["\\\']([^"\\\']+)["\\\']', raw_html or "", flags=re.I):
        href = html.unescape(href).strip()
        if not href:
            continue

        url = urllib.parse.urljoin("https://www.championat.com", href)

        if "championat.com/football/" not in url:
            continue
        if not re.search(r"/football/(news|article)-", url):
            continue
        if ".html" not in url:
            continue

        url = url.split("#", 1)[0]

        if url in seen:
            continue

        seen.add(url)
        links.append(url)

    return links


def _fetch_championat_article(url: str) -> dict[str, Any] | None:
    raw = _fetch_url(url, timeout=8)
    if not raw:
        return None

    try:
        html_text = raw.decode("utf-8", errors="ignore")
    except Exception:
        html_text = raw.decode(errors="ignore")

    title = _extract_title_from_html(html_text)
    meta_desc = _extract_meta_description(html_text)
    page_text = _clean_html_text(html_text)
    snippet = _extract_relevant_snippet(page_text)

    if not title and not snippet:
        return None

    return {
        "title": title or meta_desc or url,
        "description": snippet or meta_desc,
        "url": url,
        "source": "Championat",
        "source_domain": "championat.com",
        "published_at": None,
        "source_url": "championat_search",
        "note": "Дополнительная статья Championat из поиска. Не считать структурированным списком травм/дисквалификаций.",
    }


def _search_championat_site(home_team: str | None, away_team: str | None, max_articles: int = 8) -> list[dict[str, Any]]:
    cache_key = f"championat_search::{_norm(home_team)}::{_norm(away_team)}"
    now = time.time()

    cached = _CACHE.get(cache_key)
    if cached and now - cached[0] < CACHE_TTL_SECONDS:
        return cached[1]

    home_aliases = _preferred_search_aliases(home_team, limit=4)
    away_aliases = _preferred_search_aliases(away_team, limit=4)

    if not home_aliases or not away_aliases:
        _CACHE[cache_key] = (now, [])
        return []

    queries = []
    search_suffixes = ["", " травмы", " состав", " потери", " дисквалификация", " не сыграет"]

    # Use a small matrix to avoid aggressive crawling.
    for h in home_aliases[:3]:
        for a in away_aliases[:3]:
            for suffix in search_suffixes:
                q = f"{h} {a}{suffix}".strip()
                if q not in queries:
                    queries.append(q)

    found_links = []
    seen_links = set()

    for q in queries[:18]:
        search_url = "https://www.championat.com/search/?q=" + urllib.parse.quote(q)
        raw = _fetch_url(search_url, timeout=8)
        if not raw:
            continue

        try:
            search_html = raw.decode("utf-8", errors="ignore")
        except Exception:
            search_html = raw.decode(errors="ignore")

        links = _extract_championat_links(search_html)

        for link in links:
            if link in seen_links:
                continue
            seen_links.add(link)
            found_links.append(link)

        if len(found_links) >= max_articles * 2:
            break

    articles = []
    for link in found_links[: max_articles * 2]:
        item = _fetch_championat_article(link)
        if not item:
            continue
        articles.append(item)
        if len(articles) >= max_articles:
            break

    _CACHE[cache_key] = (now, articles)
    logger.info(
        "Championat search loaded | home=%s | away=%s | queries=%s | links=%s | articles=%s",
        home_team,
        away_team,
        len(queries[:18]),
        len(found_links),
        len(articles),
    )
    return articles


def get_championat_match_news(
    home_team: str | None,
    away_team: str | None,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """
    Supplemental Russian football news from Championat.

    Источники:
    - RSS football news;
    - fallback search по Championat для травм/составов/потерь.

    Важно:
    - это НЕ structured injury data;
    - статья допускается только при совпадении по одной из команд;
    - injury/lineup keywords повышают релевантность, но сами по себе статью не пропускают.
    """
    rss_articles = _load_championat_feed()
    search_articles = _search_championat_site(home_team, away_team, max_articles=8)

    articles = []
    seen_urls = set()

    for item in (rss_articles or []) + (search_articles or []):
        url = item.get("url") or ""
        key = url.strip().lower() or (item.get("title") or "").strip().lower()
        if not key or key in seen_urls:
            continue
        seen_urls.add(key)
        articles.append(item)

    if not articles:
        return []

    home_aliases = _aliases(home_team)
    away_aliases = _aliases(away_team)

    scored: list[tuple[int, dict[str, Any]]] = []

    for article in articles:
        blob = _norm(
            " ".join(
                [
                    article.get("title") or "",
                    article.get("description") or "",
                    article.get("url") or "",
                ]
            )
        )

        home_hit = any(a and a in blob for a in home_aliases)
        away_hit = any(a and a in blob for a in away_aliases)

        # Новости про травмы/тренеров без совпадения по команде не берём.
        if not home_hit and not away_hit:
            continue

        injury_hit = any(k in blob for k in INJURY_NEWS_KEYWORDS)
        football_hit = any(k in blob for k in FOOTBALL_KEYWORDS)

        score = 0

        if home_hit:
            score += 6
        if away_hit:
            score += 6
        if home_hit and away_hit:
            score += 8

        if injury_hit:
            score += 7
        if football_hit:
            score += 1

        # Search articles are usually more targeted than RSS.
        if article.get("source_url") == "championat_search":
            score += 3

        enriched = dict(article)
        enriched["relevance_score"] = score
        enriched["matched_home"] = home_hit
        enriched["matched_away"] = away_hit
        enriched["injury_or_lineup_hint"] = injury_hit
        enriched["note"] = (
            "Дополнительная новость Championat. "
            "Не считать структурированным списком травм/дисквалификаций. "
            "Если в тексте есть упоминание травмы/состава, формулировать как новостное упоминание, а не как verified injury report."
        )
        scored.append((score, enriched))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [x[1] for x in scored[:limit]]

# ---------------------------------------------------------------------------
# Championat match-center injuries override
# ---------------------------------------------------------------------------
# This block is intentionally appended as an override to avoid fragile in-place
# replacement. It extends get_championat_match_news() with Championat match-center
# pages containing the section "Травмированные игроки".
_CHAMPIONAT_MATCH_INJURIES_OVERRIDE = True

import urllib.parse as _champ_urllib_parse


def _champ_has_cyrillic(value: str) -> bool:
    return bool(re.search(r"[а-яА-ЯёЁ]", value or ""))


def _champ_preferred_aliases(team: str | None, limit: int = 5) -> list[str]:
    aliases = _aliases(team)
    cyr = []
    latin = []

    for a in aliases:
        a = _norm(a)
        if not a:
            continue
        if len(a) > 40:
            continue

        if _champ_has_cyrillic(a):
            cyr.append(a)
        else:
            latin.append(a)

    cyr = sorted(set(cyr), key=lambda x: (len(x), x))
    latin = sorted(set(latin), key=lambda x: (len(x), x))

    result = []
    for item in cyr + latin:
        if item not in result:
            result.append(item)

    return result[:limit]


def _champ_decode_html(raw: bytes | str) -> str:
    if isinstance(raw, bytes):
        text = raw.decode("utf-8", errors="ignore")
    else:
        text = str(raw or "")

    # Some modern pages can contain JSON with escaped Cyrillic.
    if "\\u04" in text or "\\u041" in text or "\\u042" in text or "\\u043" in text:
        try:
            text = text + " " + text.encode("utf-8", errors="ignore").decode("unicode_escape", errors="ignore")
        except Exception:
            pass

    return text


def _champ_clean_html(raw_html: str) -> str:
    value = raw_html or ""
    value = re.sub(r"(?is)<script[^>]*>.*?</script>", " ", value)
    value = re.sub(r"(?is)<style[^>]*>.*?</style>", " ", value)
    value = re.sub(r"(?is)<noscript[^>]*>.*?</noscript>", " ", value)
    value = re.sub(r"(?is)<[^>]+>", " ", value)
    value = html.unescape(value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def _champ_title(raw_html: str) -> str:
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw_html or "")
    if not m:
        return ""
    return _champ_clean_html(m.group(1))


def _champ_extract_football_links(raw_html: str) -> list[str]:
    links = []
    seen = set()

    for href in re.findall(r'href=["\']([^"\']+)["\']', raw_html or "", flags=re.I):
        href = html.unescape(href).strip()
        if not href:
            continue

        url = _champ_urllib_parse.urljoin("https://www.championat.com", href)
        url = url.split("#", 1)[0]

        if "championat.com/football/" not in url:
            continue

        # Keep news/articles and likely match-center/tournament pages.
        is_candidate = (
            ".html" in url
            or "/match/" in url
            or "/tournament/" in url
            or "/_football/" in url
            or "/_championsleague/" in url
        )
        if not is_candidate:
            continue

        bad_parts = [
            "/photo/",
            "/video/",
            "/tag/",
            "/person/",
            "/team/",
            "/stat/",
            "/table/",
            "/calendar/",
        ]
        if any(x in url for x in bad_parts):
            continue

        if url in seen:
            continue

        seen.add(url)
        links.append(url)

    return links


def _champ_team_hits(text: str, home_team: str | None, away_team: str | None) -> tuple[bool, bool]:
    blob = _norm(text)

    home_aliases = _aliases(home_team)
    away_aliases = _aliases(away_team)

    home_hit = any(a and a in blob for a in home_aliases)
    away_hit = any(a and a in blob for a in away_aliases)

    return home_hit, away_hit


def _champ_extract_injury_section(page_text: str, max_len: int = 1800) -> str:
    if not page_text:
        return ""

    text = re.sub(r"\s+", " ", page_text).strip()
    low = text.lower().replace("ё", "е")

    headings = [
        "травмированные игроки",
        "травмированые игроки",
        "травмированные",
        "травмы",
        "injured players",
        "injuries",
    ]

    positions = []
    for h in headings:
        pos = low.find(h)
        if pos >= 0:
            positions.append(pos)

    if not positions:
        return ""

    start = min(positions)

    stop_markers = [
        "дисквалифицированные игроки",
        "дисквалификации",
        "последние матчи",
        "личные встречи",
        "очные встречи",
        "турнирная таблица",
        "коэффициенты",
        "прогноз",
        "составы команд",
        "стартовые составы",
        "статистика",
        "новости",
        "судьи",
        "трансляция",
        "комментарии",
    ]

    end_candidates = []
    for marker in stop_markers:
        pos = low.find(marker, start + 30)
        if pos >= 0:
            end_candidates.append(pos)

    end = min(end_candidates) if end_candidates else min(len(text), start + max_len)

    section = text[start:end].strip()
    section = section[:max_len].strip()

    # Avoid useless tiny fragments.
    if len(section) < 30:
        return ""

    return section


def _champ_fetch_match_injury_item(
    url: str,
    home_team: str | None,
    away_team: str | None,
) -> dict | None:
    raw = _fetch_url(url, timeout=8)
    if not raw:
        return None

    html_text = _champ_decode_html(raw)
    text = _champ_clean_html(html_text)
    title = _champ_title(html_text)

    injury_section = _champ_extract_injury_section(text)
    if not injury_section:
        return None

    home_hit, away_hit = _champ_team_hits(
        " ".join([title, text[:8000], url]),
        home_team,
        away_team,
    )

    # For match-center injury blocks require both teams to avoid wrong match pages.
    if not (home_hit and away_hit):
        return None

    return {
        "title": title or "Championat match-center: Травмированные игроки",
        "description": injury_section,
        "url": url,
        "source": "Championat",
        "source_domain": "championat.com",
        "published_at": None,
        "source_url": "championat_match_injuries",
        "relevance_score": 100,
        "matched_home": home_hit,
        "matched_away": away_hit,
        "injury_or_lineup_hint": True,
        "note": (
            "Блок Championat 'Травмированные игроки' из матч-центра. "
            "Это внешний raw injury context; не смешивать с внутренним verified structured report."
        ),
    }


def _champ_search_match_injury_blocks(
    home_team: str | None,
    away_team: str | None,
    max_items: int = 4,
) -> list[dict]:
    cache_key = f"championat_match_injury_blocks::{_norm(home_team)}::{_norm(away_team)}"
    now = time.time()

    cached = _CACHE.get(cache_key)
    if cached and now - cached[0] < CACHE_TTL_SECONDS:
        return cached[1]

    home_aliases = _champ_preferred_aliases(home_team, limit=4)
    away_aliases = _champ_preferred_aliases(away_team, limit=4)

    if not home_aliases or not away_aliases:
        _CACHE[cache_key] = (now, [])
        return []

    queries = []
    suffixes = [
        "",
        " травмированные игроки",
        " травмы",
        " матч",
        " составы",
        " лига чемпионов",
    ]

    for h in home_aliases[:3]:
        for a in away_aliases[:3]:
            for suffix in suffixes:
                q = f"{h} {a}{suffix}".strip()
                if q not in queries:
                    queries.append(q)

    candidate_links = []
    seen_links = set()

    # 1) Search pages.
    for q in queries[:24]:
        search_urls = [
            "https://www.championat.com/search/?q=" + _champ_urllib_parse.quote(q),
            "https://www.championat.com/football/?q=" + _champ_urllib_parse.quote(q),
        ]

        for search_url in search_urls:
            raw = _fetch_url(search_url, timeout=8)
            if not raw:
                continue

            html_text = _champ_decode_html(raw)
            links = _champ_extract_football_links(html_text)

            for link in links:
                if link in seen_links:
                    continue
                seen_links.add(link)
                candidate_links.append(link)

            if len(candidate_links) >= 80:
                break

        if len(candidate_links) >= 80:
            break

    # 2) Relevant RSS news pages can link to match-center. Use them as seeds too.
    try:
        rss_items = _load_championat_feed()
    except Exception:
        rss_items = []

    for item in rss_items or []:
        url = item.get("url") or ""
        title = item.get("title") or ""
        desc = item.get("description") or ""

        home_hit, away_hit = _champ_team_hits(
            " ".join([title, desc, url]),
            home_team,
            away_team,
        )

        if not (home_hit and away_hit):
            continue

        if url and url not in seen_links:
            seen_links.add(url)
            candidate_links.append(url)

        raw = _fetch_url(url, timeout=8) if url else None
        if not raw:
            continue

        html_text = _champ_decode_html(raw)
        links = _champ_extract_football_links(html_text)

        for link in links:
            if link in seen_links:
                continue
            seen_links.add(link)
            candidate_links.append(link)

    found = []
    for link in candidate_links[:120]:
        item = _champ_fetch_match_injury_item(link, home_team, away_team)
        if not item:
            continue

        found.append(item)

        if len(found) >= max_items:
            break

    _CACHE[cache_key] = (now, found)

    logger.info(
        "Championat match injury blocks | home=%s | away=%s | queries=%s | candidates=%s | found=%s",
        home_team,
        away_team,
        len(queries[:24]),
        len(candidate_links),
        len(found),
    )

    return found


_get_championat_match_news_without_match_injuries = get_championat_match_news


def get_championat_match_news(
    home_team: str | None,
    away_team: str | None,
    limit: int = 8,
) -> list[dict]:
    """
    Extended Championat collector:
    1) Championat match-center block 'Травмированные игроки';
    2) existing Championat RSS/search news.
    """
    injury_items = _champ_search_match_injury_blocks(home_team, away_team, max_items=4)
    base_items = _get_championat_match_news_without_match_injuries(
        home_team,
        away_team,
        limit=max(limit, 8),
    )

    merged = []
    seen = set()

    for item in (injury_items or []) + (base_items or []):
        url = str(item.get("url") or "").strip().lower()
        title = str(item.get("title") or "").strip().lower()
        desc = str(item.get("description") or "").strip().lower()[:120]
        key = url or f"{title}:{desc}"

        if not key or key in seen:
            continue

        seen.add(key)
        merged.append(item)

    merged.sort(key=lambda x: int(x.get("relevance_score") or 0), reverse=True)
    return merged[:limit]


# ---------------------------------------------------------------------------
# Championat match-center injuries final override v2
# ---------------------------------------------------------------------------
# Fixes false positives from generic league pages and supports direct match URLs
# from backend/src/data/championat_match_urls.json.
_CHAMPIONAT_MATCH_INJURIES_FINAL_V2 = True

import json as _champ_json
from pathlib import Path as _champ_Path


def _champ_v2_data_file() -> _champ_Path:
    return _champ_Path(__file__).resolve().parents[1] / "data" / "championat_match_urls.json"


def _champ_v2_load_url_registry() -> list[dict]:
    path = _champ_v2_data_file()

    if not path.exists():
        return []

    try:
        data = _champ_json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning("Championat URL registry read failed | path=%s | error=%s", path, e)
        return []

    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]

    return []


def _champ_v2_team_match(a: str | None, b: str | None) -> bool:
    a_aliases = set(_aliases(a))
    b_aliases = set(_aliases(b))

    if not a_aliases or not b_aliases:
        return False

    return bool(a_aliases & b_aliases)


def _champ_v2_registry_urls(home_team: str | None, away_team: str | None) -> list[str]:
    urls = []

    for row in _champ_v2_load_url_registry():
        row_home = row.get("home")
        row_away = row.get("away")
        url = str(row.get("url") or "").strip()

        if not url:
            continue

        same_order = (
            _champ_v2_team_match(home_team, row_home)
            and _champ_v2_team_match(away_team, row_away)
        )
        reverse_order = (
            _champ_v2_team_match(home_team, row_away)
            and _champ_v2_team_match(away_team, row_home)
        )

        if same_order or reverse_order:
            clean_url = url.split("#", 1)[0]
            if clean_url not in urls:
                urls.append(clean_url)

    return urls


def _champ_v2_is_generic_league_page(item: dict) -> bool:
    url = str(item.get("url") or "").lower()
    title = _norm(item.get("title") or "")
    desc = _norm(item.get("description") or "")

    # Championat league landing pages, not match pages.
    generic_url_patterns = [
        "/football/_russiapl.html",
        "/football/_england.html",
        "/football/_spain.html",
        "/football/_italy.html",
        "/football/_france.html",
        "/football/_germany.html",
        "/football/_ucl.html",
        "/football/_europa-league.html",
        "/football/_conference-league.html",
    ]

    if any(p in url for p in generic_url_patterns):
        return True

    # Any /football/_xxx.html without /match/ is likely tournament/league landing.
    if re.search(r"/football/_[a-z0-9_-]+\.html$", url) and "/match/" not in url:
        return True

    generic_title_bits = [
        "российская премьер-лига",
        "английская премьер-лига",
        "чемпионат англии",
        "чемпионат испании",
        "чемпионат италии",
        "чемпионат франции",
        "чемпионат германии",
        "таблица",
        "календарь игр",
        "расписание матчей",
    ]

    if any(x in title for x in generic_title_bits) and "/match/" not in url:
        return True

    # The real match preview should have the exact injury heading, not just random "травмы".
    if item.get("source_url") in {"championat_match_injuries", "championat_match_preview_injuries"}:
        if "травмированные игроки" not in desc:
            return True

    return False


def _champ_v2_fetch_direct_match_injuries(
    home_team: str | None,
    away_team: str | None,
    max_items: int = 3,
) -> list[dict]:
    cache_key = f"championat_direct_match_injuries_v2::{_norm(home_team)}::{_norm(away_team)}"
    now = time.time()

    cached = _CACHE.get(cache_key)
    if cached and now - cached[0] < CACHE_TTL_SECONDS:
        return cached[1]

    urls = _champ_v2_registry_urls(home_team, away_team)
    found = []

    for url in urls:
        item = _champ_fetch_match_injury_item(url, home_team, away_team)
        if not item:
            continue

        if _champ_v2_is_generic_league_page(item):
            continue

        item = dict(item)
        item["source_url"] = "championat_match_preview_injuries"
        item["relevance_score"] = 150
        item["injury_or_lineup_hint"] = True
        item["note"] = (
            "Прямой блок Championat match preview 'Травмированные игроки'. "
            "Это внешний raw injury context из матч-центра Championat."
        )

        found.append(item)

        if len(found) >= max_items:
            break

    _CACHE[cache_key] = (now, found)

    logger.info(
        "Championat direct match injuries v2 | home=%s | away=%s | urls=%s | found=%s",
        home_team,
        away_team,
        len(urls),
        len(found),
    )

    return found


_get_championat_match_news_before_final_v2 = get_championat_match_news


def get_championat_match_news(
    home_team: str | None,
    away_team: str | None,
    limit: int = 8,
) -> list[dict]:
    """
    Final Championat collector:
    - direct match preview injury blocks from registry;
    - previous RSS/search news;
    - filters false-positive generic league pages.
    """
    direct_injury_items = _champ_v2_fetch_direct_match_injuries(
        home_team,
        away_team,
        max_items=3,
    )

    base_items = _get_championat_match_news_before_final_v2(
        home_team,
        away_team,
        limit=max(limit, 10),
    )

    merged = []
    seen = set()

    for item in (direct_injury_items or []) + (base_items or []):
        if not item:
            continue

        if _champ_v2_is_generic_league_page(item):
            continue

        url = str(item.get("url") or "").strip().lower()
        title = str(item.get("title") or "").strip().lower()
        desc = str(item.get("description") or "").strip().lower()[:180]
        key = url or f"{title}:{desc}"

        if not key or key in seen:
            continue

        seen.add(key)
        merged.append(item)

    merged.sort(key=lambda x: int(x.get("relevance_score") or 0), reverse=True)
    return merged[:limit]


# ---------------------------------------------------------------------------
# Championat auto match registry v3
# ---------------------------------------------------------------------------
# Builds/updates backend/src/data/championat_match_urls.json automatically
# by crawling Championat football/tournament pages and extracting match-center URLs.
_CHAMPIONAT_AUTO_REGISTRY_V3 = True

import json as _champ_v3_json
from pathlib import Path as _champ_v3_Path
from datetime import datetime as _champ_v3_datetime


def _champ_v3_data_dir() -> _champ_v3_Path:
    return _champ_v3_Path(__file__).resolve().parents[1] / "data"


def _champ_v3_registry_path() -> _champ_v3_Path:
    return _champ_v3_data_dir() / "championat_match_urls.json"


def _champ_v3_seed_path() -> _champ_v3_Path:
    return _champ_v3_data_dir() / "championat_registry_seeds.json"


def _champ_v3_default_seeds() -> list[str]:
    return [
        "https://www.championat.com/football/",
        "https://www.championat.com/football/_ucl/",
        "https://www.championat.com/football/_russiapl/",
        "https://www.championat.com/football/_england/",
        "https://www.championat.com/football/_spain/",
        "https://www.championat.com/football/_italy/",
        "https://www.championat.com/football/_germany/",
        "https://www.championat.com/football/_france/",
        "https://www.championat.com/football/_europa-league/",
        "https://www.championat.com/football/_conference-league/",
    ]


def _champ_v3_load_seeds() -> list[str]:
    path = _champ_v3_seed_path()

    seeds = []

    if path.exists():
        try:
            data = _champ_v3_json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                seeds.extend([str(x).strip() for x in data if str(x).strip()])
        except Exception as e:
            logger.warning("Championat seed file read failed | path=%s | error=%s", path, e)

    seeds.extend(_champ_v3_default_seeds())

    result = []
    for url in seeds:
        url = str(url or "").strip()
        if not url:
            continue
        if url not in result:
            result.append(url)

    return result


def _champ_v3_load_registry() -> list[dict]:
    path = _champ_v3_registry_path()

    if not path.exists():
        return []

    try:
        data = _champ_v3_json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning("Championat registry read failed | path=%s | error=%s", path, e)
        return []

    if not isinstance(data, list):
        return []

    return [x for x in data if isinstance(x, dict)]


def _champ_v3_save_registry(rows: list[dict]) -> None:
    path = _champ_v3_registry_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    clean = []
    seen = set()

    for row in rows:
        if not isinstance(row, dict):
            continue

        url = str(row.get("url") or "").strip()
        if not url:
            continue

        url = url.split("#", 1)[0].rstrip("/") + "/"

        key = url.lower()
        if key in seen:
            continue

        seen.add(key)

        item = dict(row)
        item["url"] = url
        clean.append(item)

    clean.sort(key=lambda x: str(x.get("url") or ""))

    path.write_text(
        _champ_v3_json.dumps(clean, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _champ_v3_extract_match_urls(raw_html: str) -> list[str]:
    urls = []
    seen = set()

    # Typical Championat match-center URL:
    # /football/_ucl/tournament/6560/match/1302924/
    patterns = [
        r'href=["\']([^"\']*/football/_[^"\']+/tournament/\d+/match/\d+/?[^"\']*)["\']',
        r'https?://www\.championat\.com/football/_[^"\']+/tournament/\d+/match/\d+/?',
    ]

    for pattern in patterns:
        for value in re.findall(pattern, raw_html or "", flags=re.I):
            value = html.unescape(str(value or "")).strip()
            if not value:
                continue

            url = _champ_urllib_parse.urljoin("https://www.championat.com", value)
            url = url.split("#", 1)[0]
            url = url.split("?", 1)[0]
            url = url.rstrip("/") + "/"

            if "championat.com/football/_" not in url:
                continue
            if "/tournament/" not in url or "/match/" not in url:
                continue

            if url in seen:
                continue

            seen.add(url)
            urls.append(url)

    return urls


def _champ_v3_extract_tournament_urls(raw_html: str) -> list[str]:
    urls = []
    seen = set()

    patterns = [
        r'href=["\']([^"\']*/football/_[^"\']+/tournament/\d+/?[^"\']*)["\']',
        r'https?://www\.championat\.com/football/_[^"\']+/tournament/\d+/?',
    ]

    for pattern in patterns:
        for value in re.findall(pattern, raw_html or "", flags=re.I):
            value = html.unescape(str(value or "")).strip()
            if not value:
                continue

            url = _champ_urllib_parse.urljoin("https://www.championat.com", value)
            url = url.split("#", 1)[0]
            url = url.split("?", 1)[0]
            url = url.rstrip("/") + "/"

            if "/match/" in url:
                continue
            if "championat.com/football/_" not in url:
                continue
            if "/tournament/" not in url:
                continue

            if url in seen:
                continue

            seen.add(url)
            urls.append(url)

    return urls


def _champ_v3_parse_match_title(title: str) -> tuple[str, str, str | None]:
    """
    Example:
    ПСЖ - Бавария, 28 апреля 2026 - смотреть онлайн...
    """
    title = re.sub(r"\s+", " ", title or "").strip()

    # Cut SEO tail.
    title = re.sub(r"\s+-\s+смотреть онлайн.*$", "", title, flags=re.I)
    title = re.sub(r"\s+-\s+прямая трансляция.*$", "", title, flags=re.I)

    m = re.match(
        r"^(.+?)\s+[-–—]\s+(.+?),\s+(\d{1,2}\s+[а-яА-ЯёЁa-zA-Z]+\s+\d{4})",
        title,
        flags=re.I,
    )
    if m:
        return m.group(1).strip(), m.group(2).strip(), m.group(3).strip()

    m = re.match(r"^(.+?)\s+[-–—]\s+(.+?)(?:,|\s+-\s+|$)", title, flags=re.I)
    if m:
        return m.group(1).strip(), m.group(2).strip(), None

    return "", "", None


def _champ_v3_fetch_match_row(url: str) -> dict | None:
    raw = _fetch_url(url, timeout=10)
    if not raw:
        return None

    html_text = _champ_decode_html(raw)
    title = _champ_title(html_text)

    home, away, date_ru = _champ_v3_parse_match_title(title)

    if not home or not away:
        return None

    text = _champ_clean_html(html_text)
    has_injury_heading = "травмированные игроки" in text.lower().replace("ё", "е")

    return {
        "home": home,
        "away": away,
        "date_ru": date_ru,
        "url": url.split("#", 1)[0].split("?", 1)[0].rstrip("/") + "/",
        "title": title,
        "source": "championat_auto_registry_v3",
        "has_injury_heading": bool(has_injury_heading),
        "updated_at": _champ_v3_datetime.utcnow().isoformat(timespec="seconds") + "Z",
    }


def _champ_v3_discover_registry(
    max_seed_pages: int = 80,
    max_tournament_pages: int = 120,
    max_match_pages: int = 300,
) -> list[dict]:
    """
    Crawls Championat football pages and updates championat_match_urls.json.

    This is safe to run from scheduler daily/hourly.
    It is also called lazily when direct URL lookup misses.
    """
    existing = _champ_v3_load_registry()
    existing_by_url = {
        str(x.get("url") or "").split("#", 1)[0].split("?", 1)[0].rstrip("/") + "/": x
        for x in existing
        if x.get("url")
    }

    seeds = _champ_v3_load_seeds()

    tournament_urls = []
    match_urls = []
    seen_pages = set()

    def _add_unique(target: list[str], url: str) -> None:
        url = str(url or "").split("#", 1)[0].split("?", 1)[0].rstrip("/") + "/"
        if not url:
            return
        if url not in target:
            target.append(url)

    # Step 1: seed pages.
    for seed in seeds[:max_seed_pages]:
        seed = str(seed or "").strip()
        if not seed or seed in seen_pages:
            continue

        seen_pages.add(seed)

        raw = _fetch_url(seed, timeout=10)
        if not raw:
            continue

        html_text = _champ_decode_html(raw)

        for url in _champ_v3_extract_tournament_urls(html_text):
            _add_unique(tournament_urls, url)

        for url in _champ_v3_extract_match_urls(html_text):
            _add_unique(match_urls, url)

    # Step 2: tournament pages.
    for url in tournament_urls[:max_tournament_pages]:
        if url in seen_pages:
            continue

        seen_pages.add(url)

        raw = _fetch_url(url, timeout=10)
        if not raw:
            continue

        html_text = _champ_decode_html(raw)

        for match_url in _champ_v3_extract_match_urls(html_text):
            _add_unique(match_urls, match_url)

    # Step 3: match pages -> registry rows.
    added_or_updated = 0

    for url in match_urls[:max_match_pages]:
        row = _champ_v3_fetch_match_row(url)
        if not row:
            continue

        existing_by_url[row["url"]] = row
        added_or_updated += 1

    rows = list(existing_by_url.values())
    _champ_v3_save_registry(rows)

    logger.info(
        "Championat auto registry v3 updated | seeds=%s | tournaments=%s | matches_seen=%s | rows=%s | updated=%s",
        len(seeds[:max_seed_pages]),
        len(tournament_urls),
        len(match_urls),
        len(rows),
        added_or_updated,
    )

    return rows


def _champ_v3_row_matches(row: dict, home_team: str | None, away_team: str | None) -> bool:
    row_home = row.get("home")
    row_away = row.get("away")

    same_order = (
        _champ_v2_team_match(home_team, row_home)
        and _champ_v2_team_match(away_team, row_away)
    )
    reverse_order = (
        _champ_v2_team_match(home_team, row_away)
        and _champ_v2_team_match(away_team, row_home)
    )

    return bool(same_order or reverse_order)


def _champ_v3_registry_urls_lookup(home_team: str | None, away_team: str | None) -> list[str]:
    rows = _champ_v3_load_registry()

    urls = []
    for row in rows:
        if not _champ_v3_row_matches(row, home_team, away_team):
            continue

        url = str(row.get("url") or "").strip()
        if not url:
            continue

        url = url.split("#", 1)[0].split("?", 1)[0].rstrip("/") + "/"

        if url not in urls:
            urls.append(url)

    return urls


# Override v2 URL lookup: manual registry first, auto registry second,
# lazy discover on miss.
_champ_v2_registry_urls_before_auto_v3 = _champ_v2_registry_urls


def _champ_v2_registry_urls(home_team: str | None, away_team: str | None) -> list[str]:
    urls = _champ_v2_registry_urls_before_auto_v3(home_team, away_team)

    for url in _champ_v3_registry_urls_lookup(home_team, away_team):
        if url not in urls:
            urls.append(url)

    if urls:
        return urls

    # Lazy discovery only on miss. Scheduler should keep registry warm.
    try:
        _champ_v3_discover_registry(max_seed_pages=80, max_tournament_pages=120, max_match_pages=300)
    except Exception as e:
        logger.warning(
            "Championat lazy registry discovery failed | home=%s | away=%s | error=%s",
            home_team,
            away_team,
            e,
        )

    for url in _champ_v3_registry_urls_lookup(home_team, away_team):
        if url not in urls:
            urls.append(url)

    return urls


# Improve injury section extraction: stop before H2H/stat/history blocks.
def _champ_extract_injury_section(page_text: str, max_len: int = 1400) -> str:
    if not page_text:
        return ""

    text = re.sub(r"\s+", " ", page_text).strip()
    low = text.lower().replace("ё", "е")

    headings = [
        "травмированные игроки",
        "травмированые игроки",
        "injured players",
        "injuries",
    ]

    positions = []
    for h in headings:
        pos = low.find(h)
        if pos >= 0:
            positions.append(pos)

    if not positions:
        return ""

    start = min(positions)

    stop_markers = [
        "история личных встреч",
        "статистика всех встреч",
        "личные встречи",
        "очные встречи",
        "последние игры",
        "выступление в турнире",
        "соотношение статистических данных",
        "турнирная таблица",
        "коэффициенты",
        "прогноз",
        "составы команд",
        "стартовые составы",
        "статистика",
        "новости",
        "судьи",
        "трансляция",
        "комментарии",
        "дисквалифицированные игроки",
        "дисквалификации",
    ]

    end_candidates = []
    for marker in stop_markers:
        pos = low.find(marker, start + 30)
        if pos >= 0:
            end_candidates.append(pos)

    end = min(end_candidates) if end_candidates else min(len(text), start + max_len)

    section = text[start:end].strip()
    section = section[:max_len].strip()

    section = re.sub(
        r"(Травмированные игроки\s*){2,}",
        "Травмированные игроки ",
        section,
        flags=re.I,
    )
    section = re.sub(r"\s+", " ", section).strip()

    if len(section) < 30:
        return ""

    return section


# ---------------------------------------------------------------------------
# Championat context compact override v5
# ---------------------------------------------------------------------------
_CHAMPIONAT_CONTEXT_COMPACT_V5 = True

_get_championat_match_news_before_compact_v5 = get_championat_match_news


def get_championat_match_news(
    home_team: str | None,
    away_team: str | None,
    limit: int = 8,
) -> list[dict]:
    items = _get_championat_match_news_before_compact_v5(
        home_team,
        away_team,
        limit=limit,
    )

    compact = []

    for item in items or []:
        item = dict(item)

        source_url = str(item.get("source_url") or "")

        if source_url in {"championat_match_preview_injuries", "championat_match_injuries"}:
            desc = str(item.get("description") or "")
            desc = desc.replace("Травмированные игроки Травмированные игроки", "Травмированные игроки")
            desc = desc.split("История личных встреч", 1)[0]
            desc = desc.split("Статистика всех встреч", 1)[0]
            desc = desc.split("Последние игры", 1)[0]
            desc = desc.strip()

            if len(desc) > 900:
                desc = desc[:900].rsplit(" ", 1)[0].strip() + "..."

            item["description"] = desc
            item["title"] = "Championat match preview: Травмированные игроки"
            item["published_at"] = item.get("published_at") or None

        compact.append(item)

    return compact

