import html
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.utils.logger import logger


_CACHE: dict[str, dict] = {}
_CACHE_TIME: dict[str, float] = {}

CACHE_TTL_SECONDS = int(os.getenv("TEAM_NEWS_CACHE_TTL_SECONDS", "7200"))
TEAM_NEWS_ENABLED = os.getenv("TEAM_NEWS_PROVIDER_ENABLED", "1").strip().lower() in {"1", "true", "yes", "y", "on"}
SPORTSMOLE_ENABLED = os.getenv("SPORTSMOLE_INJURY_ENABLED", "0").strip().lower() in {"1", "true", "yes", "y", "on"}
GOOGLE_ENABLED = os.getenv("GOOGLE_TEAM_NEWS_ENABLED", "1").strip().lower() in {"1", "true", "yes", "y", "on"}

MAX_LINES_PER_TEAM = int(os.getenv("TEAM_NEWS_MAX_LINES_PER_TEAM", "18"))


SPORTSMOLE_TEAM_SLUGS = {
    # England / common
    "arsenal": "arsenal",
    "arsenal fc": "arsenal",
    "aston villa": "aston-villa",
    "aston villa fc": "aston-villa",
    "bournemouth": "bournemouth",
    "afc bournemouth": "bournemouth",
    "brentford": "brentford",
    "brentford fc": "brentford",
    "brighton": "brighton-and-hove-albion",
    "brighton and hove albion": "brighton-and-hove-albion",
    "brighton & hove albion": "brighton-and-hove-albion",
    "burnley": "burnley",
    "burnley fc": "burnley",
    "chelsea": "chelsea",
    "chelsea fc": "chelsea",
    "crystal palace": "crystal-palace",
    "crystal palace fc": "crystal-palace",
    "everton": "everton",
    "everton fc": "everton",
    "fulham": "fulham",
    "fulham fc": "fulham",
    "leeds": "leeds-united",
    "leeds united": "leeds-united",
    "leeds united fc": "leeds-united",
    "liverpool": "liverpool",
    "liverpool fc": "liverpool",
    "manchester city": "man-city",
    "man city": "man-city",
    "manchester city fc": "man-city",
    "manchester united": "man-utd",
    "man united": "man-utd",
    "man utd": "man-utd",
    "manchester united fc": "man-utd",
    "newcastle": "newcastle-united",
    "newcastle united": "newcastle-united",
    "newcastle united fc": "newcastle-united",
    "nottingham forest": "nottingham-forest",
    "nottingham forest fc": "nottingham-forest",
    "southampton": "southampton",
    "southampton fc": "southampton",
    "tottenham": "tottenham-hotspur",
    "tottenham hotspur": "tottenham-hotspur",
    "tottenham hotspur fc": "tottenham-hotspur",
    "spurs": "tottenham-hotspur",
    "west ham": "west-ham-united",
    "west ham united": "west-ham-united",
    "west ham united fc": "west-ham-united",
    "wolves": "wolverhampton-wanderers",
    "wolverhampton": "wolverhampton-wanderers",
    "wolverhampton wanderers": "wolverhampton-wanderers",
    "sunderland": "sunderland",
    "sunderland afc": "sunderland",
    "sheffield united": "sheffield-united",
    "norwich": "norwich-city",
    "norwich city": "norwich-city",
    "watford": "watford",
    "leicester": "leicester-city",
    "leicester city": "leicester-city",
    "ipswich": "ipswich-town",
    "ipswich town": "ipswich-town",
    "coventry": "coventry-city",
    "coventry city": "coventry-city",
    "middlesbrough": "middlesbrough",
    "blackburn": "blackburn-rovers",
    "blackburn rovers": "blackburn-rovers",
    "stoke": "stoke-city",
    "stoke city": "stoke-city",
    "swansea": "swansea-city",
    "swansea city": "swansea-city",
    "west brom": "west-bromwich-albion",
    "west bromwich albion": "west-bromwich-albion",

    # Spain
    "real madrid": "real-madrid",
    "real madrid cf": "real-madrid",
    "barcelona": "barcelona",
    "fc barcelona": "barcelona",
    "atletico madrid": "atletico-madrid",
    "atlético madrid": "atletico-madrid",
    "girona": "girona",
    "girona fc": "girona",
    "mallorca": "mallorca",
    "rcd mallorca": "mallorca",
    "real mallorca": "mallorca",
    "sevilla": "sevilla",
    "sevilla fc": "sevilla",
    "valencia": "valencia",
    "valencia cf": "valencia",
    "villarreal": "villarreal",
    "villarreal cf": "villarreal",
    "real betis": "real-betis",
    "betis": "real-betis",
    "athletic club": "athletic-bilbao",
    "athletic bilbao": "athletic-bilbao",
    "real sociedad": "real-sociedad",
    "osasuna": "osasuna",
    "ca osasuna": "osasuna",
    "getafe": "getafe",
    "getafe cf": "getafe",
    "celta": "celta-vigo",
    "celta vigo": "celta-vigo",
    "las palmas": "las-palmas",
    "ud las palmas": "las-palmas",
    "rayo vallecano": "rayo-vallecano",
    "espanyol": "espanyol",

    # Germany
    "bayern": "bayern-munich",
    "bayern munich": "bayern-munich",
    "fc bayern": "bayern-munich",
    "fc bayern münchen": "bayern-munich",
    "borussia dortmund": "borussia-dortmund",
    "dortmund": "borussia-dortmund",
    "bvb": "borussia-dortmund",
    "bayer leverkusen": "bayer-leverkusen",
    "leverkusen": "bayer-leverkusen",
    "rb leipzig": "rb-leipzig",
    "leipzig": "rb-leipzig",
    "eintracht frankfurt": "eintracht-frankfurt",
    "wolfsburg": "wolfsburg",
    "vfl wolfsburg": "wolfsburg",
    "stuttgart": "stuttgart",
    "vfb stuttgart": "stuttgart",

    # Italy
    "inter": "inter-milan",
    "inter milan": "inter-milan",
    "internazionale": "inter-milan",
    "ac milan": "ac-milan",
    "milan": "ac-milan",
    "juventus": "juventus",
    "juve": "juventus",
    "napoli": "napoli",
    "ssc napoli": "napoli",
    "roma": "roma",
    "as roma": "roma",
    "lazio": "lazio",
    "ss lazio": "lazio",
    "atalanta": "atalanta",
    "atalanta bc": "atalanta",

    # France / Europe
    "psg": "paris-saint-germain",
    "paris saint-germain": "paris-saint-germain",
    "paris saint germain": "paris-saint-germain",
    "marseille": "marseille",
    "olympique marseille": "marseille",
    "lyon": "lyon",
    "olympique lyonnais": "lyon",
    "monaco": "monaco",
    "as monaco": "monaco",
    "lille": "lille",
}


TEAM_ALIASES = {
    "leeds united fc": ["Leeds United", "Leeds", "Leeds United FC"],
    "leeds united": ["Leeds United", "Leeds", "Leeds United FC"],
    "burnley fc": ["Burnley", "Burnley FC"],
    "burnley": ["Burnley", "Burnley FC"],
    "manchester united": ["Manchester United", "Man United", "Man Utd"],
    "manchester city": ["Manchester City", "Man City"],
    "tottenham hotspur": ["Tottenham Hotspur", "Tottenham", "Spurs"],
    "newcastle united": ["Newcastle United", "Newcastle"],
    "real madrid": ["Real Madrid", "Real Madrid CF"],
    "barcelona": ["Barcelona", "FC Barcelona"],
    "atletico madrid": ["Atletico Madrid", "Atlético Madrid"],
    "bayern munich": ["Bayern Munich", "FC Bayern", "Bayern"],
    "bayer leverkusen": ["Bayer Leverkusen", "Leverkusen"],
    "psg": ["PSG", "Paris Saint-Germain", "Paris SG"],
    "girona": ["Girona", "Girona FC"],
    "girona fc": ["Girona FC", "Girona"],
    "rcd mallorca": ["RCD Mallorca", "Mallorca", "Real Mallorca"],
    "mallorca": ["Mallorca", "RCD Mallorca", "Real Mallorca"],
    "real mallorca": ["Real Mallorca", "RCD Mallorca", "Mallorca"],
}


ABSENCE_KEYWORDS = [
    "injury",
    "injuries",
    "injured",
    "ruled out",
    "unavailable",
    "will miss",
    "set to miss",
    "miss out",
    "missing",
    "absent",
    "sidelined",
    "out with",
    "out due to",
    "out injured",
    "hamstring",
    "knee",
    "ankle",
    "calf",
    "thigh",
    "groin",
    "muscle",
    "illness",
    "knock",
    "recovering",
    "recovery",
    "rehab",
]

DOUBTFUL_KEYWORDS = [
    "doubtful",
    "doubt",
    "major doubt",
    "minor doubt",
    "fitness test",
    "late fitness",
    "late call",
    "questionable",
    "uncertain",
    "50-50",
    "could return",
    "may return",
    "faces a race",
]

SUSPENSION_KEYWORDS = [
    "suspended",
    "suspension",
    "serving a ban",
    "banned",
    "red card",
    "yellow cards",
    "accumulation of cards",
]

NOISE_NAME_WORDS = {
    "Sports", "Mole", "Football", "Preview", "News", "Injury", "Injuries", "Suspension",
    "Suspensions", "Team", "Teams", "League", "Premier", "Championship", "United",
    "City", "Club", "Friday", "Saturday", "Sunday", "Monday", "Tuesday", "Wednesday",
    "Thursday", "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December", "Google", "RSS",
    "Reuters", "BBC", "Sky", "ESPN", "The", "Guardian", "Mirror", "Mail", "Article",
}



# SPANISH_TEAM_NEWS_KEYWORDS_INSTALLED
# Spanish/local football media often use these words instead of English "injury news".
ABSENCE_KEYWORDS.extend([
    "baja",
    "bajas",
    "lesionado",
    "lesionados",
    "lesionada",
    "lesionadas",
    "lesión",
    "lesion",
    "no estará",
    "no estara",
    "no jugará",
    "no jugara",
    "se pierde",
    "se perderá",
    "se perdera",
    "fuera por lesión",
    "fuera por lesion",
    "descartado",
    "descartados",
    "ausente",
    "ausentes",
    "rotura",
    "molestias",
])

DOUBTFUL_KEYWORDS.extend([
    "duda",
    "dudas",
    "seria duda",
    "será duda",
    "sera duda",
    "pendiente de evolución",
    "pendiente de evolucion",
    "entre algodones",
    "tocado",
    "tocados",
    "molestias",
    "no está al 100%",
    "no esta al 100%",
])

SUSPENSION_KEYWORDS.extend([
    "sancionado",
    "sancionados",
    "sanción",
    "sancion",
    "suspendido",
    "suspendidos",
    "acumulación de tarjetas",
    "acumulacion de tarjetas",
])


# RUSSIAN_TEAM_NEWS_KEYWORDS_INSTALLED
# Russian/local media keywords: Championat, Sports.ru, MatchTV, etc.
ABSENCE_KEYWORDS.extend([
    "травма",
    "травмы",
    "травмирован",
    "травмированы",
    "повреждение",
    "повреждения",
    "пропустит",
    "пропускает",
    "не сыграет",
    "не поможет",
    "не выйдет",
    "выбыл",
    "выбыли",
    "вне заявки",
    "не попал в заявку",
    "не попали в заявку",
    "недоступен",
    "недоступны",
    "потеря",
    "потери",
    "лазарет",
    "перелом",
    "разрыв",
    "растяжение",
    "операция",
    "восстановление",
])

DOUBTFUL_KEYWORDS.extend([
    "под вопросом",
    "сомнительно",
    "может пропустить",
    "рискует пропустить",
    "не до конца готов",
    "не полностью готов",
    "индивидуально",
    "занимается индивидуально",
    "тренируется индивидуально",
    "мышечные проблемы",
    "дискомфорт",
    "микротравма",
])

SUSPENSION_KEYWORDS.extend([
    "дисквалификация",
    "дисквалифицирован",
    "дисквалифицированы",
    "перебор карточек",
    "из-за карточек",
    "красная карточка",
    "удаление",
    "отстранён",
    "отстранен",
    "бан",
])

TEAM_ALIASES.update({
    "girona": ["Girona", "Girona FC", "Жирона"],
    "girona fc": ["Girona FC", "Girona", "Жирона"],
    "rcd mallorca": ["RCD Mallorca", "Mallorca", "Real Mallorca", "Мальорка"],
    "mallorca": ["Mallorca", "RCD Mallorca", "Real Mallorca", "Мальорка"],
    "real mallorca": ["Real Mallorca", "RCD Mallorca", "Mallorca", "Мальорка"],

    "ac pisa 1909": ["AC Pisa 1909", "Pisa", "Pisa 1909", "Пиза"],
    "pisa": ["Pisa", "AC Pisa 1909", "Pisa 1909", "Пиза"],
    "pisa 1909": ["Pisa 1909", "AC Pisa 1909", "Pisa", "Пиза"],

    "us lecce": ["US Lecce", "Lecce", "Лечче"],
    "lecce": ["Lecce", "US Lecce", "Лечче"],
})

def _session() -> requests.Session:
    session = requests.Session()
    retry = Retry(
        total=1,
        backoff_factor=0.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "OPTIONS"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


HTTP = _session()


def _clean_text(value: str) -> str:
    value = html.unescape(str(value or ""))
    value = value.replace("\n", " ").replace("\r", " ").replace("\t", " ")
    value = re.sub(r"(?is)<script.*?</script>", " ", value)
    value = re.sub(r"(?is)<style.*?</style>", " ", value)
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s{2,}", " ", value)
    return value.strip()


def _normalize_team_name(team_name: str) -> str:
    value = str(team_name or "").strip()
    value = re.sub(r"\s+", " ", value)
    return value


def _normalize_key(value: str) -> str:
    value = _normalize_team_name(value).lower()
    value = value.replace("&", "and")
    value = re.sub(r"\bfc\b", "", value).strip()
    value = re.sub(r"\bcf\b", "", value).strip()
    value = re.sub(r"\s+", " ", value)
    return value


def _extract_teams(match_name: str) -> list[str]:
    raw = str(match_name or "").strip()
    separators = [" vs ", " VS ", " v ", " V ", " - ", " — ", " – "]
    for separator in separators:
        if separator in raw:
            parts = [p.strip() for p in raw.split(separator) if p.strip()]
            if len(parts) >= 2:
                return parts[:2]
    return [raw] if raw else []


def _team_aliases(team_name: str) -> list[str]:
    normalized = _normalize_team_name(team_name)
    key = normalized.lower()
    simple = _normalize_key(normalized)

    aliases = [normalized] if normalized else []

    if key in TEAM_ALIASES:
        aliases.extend(TEAM_ALIASES[key])
    if simple in TEAM_ALIASES:
        aliases.extend(TEAM_ALIASES[simple])

    if normalized:
        if not normalized.lower().endswith(" fc"):
            aliases.append(f"{normalized} FC")
        if normalized.lower().endswith(" fc"):
            aliases.append(normalized[:-3].strip())

    result = []
    seen = set()
    for alias in aliases:
        alias = _normalize_team_name(alias)
        if not alias:
            continue
        low = alias.lower()
        if low not in seen:
            seen.add(low)
            result.append(alias)
    return result[:6]



def _contains_any_team_alias(text_value: str, team_name: str) -> bool:
    low = _clean_text(text_value).lower()
    if not low:
        return False

    for alias in _team_aliases(team_name):
        alias_low = alias.lower().strip()
        if not alias_low:
            continue

        # For short aliases require word boundaries.
        if len(alias_low) <= 4:
            if re.search(rf"\b{re.escape(alias_low)}\b", low):
                return True
        elif alias_low in low:
            return True

    return False


def _looks_like_sportsmole_nav_noise(line: str) -> bool:
    low = _clean_text(line).lower()

    if not low:
        return True

    hard_noise = [
        "today's games",
        "see all today's games",
        "see all today's previews",
        "all-time pl combined xi",
        "head-to-head record and past meetings",
        "prediction, team news, lineups football",
        "football | new",
        "football | 1 hour ago",
        "football | 2 hours ago",
        "football | 3 hours ago",
        "football | 4 hours ago",
        "football | 5 hours ago",
        "home > football >",
        "headlines football previews transfer news",
        "tables stats centre",
        "stats centre f1 tennis cricket rugby",
        "top scorers transfer talk injury news team info",
        "football predictions: today's match predictions",
    ]

    if any(fragment in low for fragment in hard_noise):
        return True

    # Typical SportsMole nav/listing chunks contain many article cards glued together.
    if low.count(" preview:") >= 2:
        return True

    if low.count(" football |") >= 2:
        return True

    if len(low) > 450 and low.count(" vs ") >= 2:
        return True

    return False


def _line_has_match_marker(line: str) -> bool:
    low = _clean_text(line).lower()
    return bool(
        re.search(r"\bvs\.?\b", low)
        or re.search(r"\bv\.?\b", low)
        or " - " in low
        or " — " in low
        or " – " in low
    )


def _line_mentions_other_match(line: str, team_name: str, opponent_name: str | None) -> bool:
    """
    If line clearly describes a match but does not mention the current opponent,
    treat it as a different fixture and reject it.
    """
    if not opponent_name:
        return False

    low = _clean_text(line).lower()

    if not _line_has_match_marker(low):
        return False

    mentions_team = _contains_any_team_alias(low, team_name)
    mentions_opponent = _contains_any_team_alias(low, opponent_name)

    # If it says "Burnley vs Manchester City" while current opponent is Leeds, reject.
    if mentions_team and not mentions_opponent and re.search(r"\bvs\.?\b|\bv\.?\b", low):
        return True

    # If it says "Man United vs Liverpool" and does not mention our team, reject.
    if not mentions_team:
        return True

    return False


def _has_relevant_absence_keyword(line: str) -> bool:
    low = _clean_text(line).lower()
    keywords = ABSENCE_KEYWORDS + DOUBTFUL_KEYWORDS + SUSPENSION_KEYWORDS
    return any(keyword in low for keyword in keywords)


def _looks_like_return_only_news(line: str) -> bool:
    low = _clean_text(line).lower()

    return bool(
        re.search(r"\bafter injury return\b", low)
        or re.search(r"\bfollowing injury return\b", low)
        or re.search(r"\breturns? from injury\b", low)
        or re.search(r"\bback from injury\b", low)
        or re.search(r"\bfit again\b", low)
        or re.search(r"\bavailable again\b", low)
    )


def _line_is_relevant_for_team(
    line: str,
    team_name: str,
    opponent_name: str | None = None,
    source: str | None = None,
) -> bool:
    cleaned = _clean_text(line)
    low = cleaned.lower()

    if len(cleaned) < 30:
        return False

    if not _has_relevant_absence_keyword(cleaned):
        return False

    if _looks_like_return_only_news(cleaned):
        # Return-only news should not become an absence.
        return False

    src = str(source or "").lower()

    if "sports mole" in src and _looks_like_sportsmole_nav_noise(cleaned):
        return False

    if _line_mentions_other_match(cleaned, team_name, opponent_name):
        return False

    mentions_team = _contains_any_team_alias(cleaned, team_name)

    # For Google/SportsMole snippets require explicit team mention.
    # This prevents assigning Man United/Liverpool injury snippets to Burnley.
    if not mentions_team:
        return False

    # Reject generic SEO snippets without any actual team-news substance.
    generic_noise = [
        "probable goal scorers and more",
        "check out injury news",
        "prediction:",
        "betting tips",
        "odds",
    ]
    if any(fragment in low for fragment in generic_noise):
        # Keep only if it also has strong absence wording.
        strong = [
            "ruled out",
            "set to miss",
            "will miss",
            "suspended",
            "doubtful",
            "facing spell out",
            "injury blow",
        ]
        if not any(fragment in low for fragment in strong):
            return False

    return True


def _looks_like_non_player_candidate(candidate: str, line: str) -> bool:
    candidate_clean = _clean_text(candidate)
    candidate_low = candidate_clean.lower()
    line_low = _clean_text(line).lower()

    if not candidate_clean:
        return True

    bad_exact = {
        "daniel farke",
        "probable goal scorers and",
        "will erling haaland score",
        "football london",
        "leeds live",
        "sports mole",
        "stats centre",
        "man cityâ",
    }

    if candidate_low in bad_exact:
        return True

    bad_fragments = [
        "injury news",
        "team news",
        "goal scorers",
        "will ",
        "score today",
        "prediction",
        "football london",
        "leeds live",
        "sports mole",
        "stats centre",
        "transfer talk",
        "top scorers",
        "headlines football",
        "чемпионат",
        "прогноз",
        "ставки",
        "коэффициенты",
        "новости команды",
        "составы",
        "турнирная таблица",
        "матч",
    ]

    if any(fragment in candidate_low for fragment in bad_fragments):
        return True

    # Manager/boss mentioned before "injury update" is usually the source of the update,
    # not the injured player.
    manager_context_patterns = [
        rf"{re.escape(candidate_low)} injury update",
        rf"{re.escape(candidate_low)} update",
        rf"{re.escape(candidate_low)} press conference",
        rf"{re.escape(candidate_low)} said",
    ]

    if any(re.search(pattern, line_low) for pattern in manager_context_patterns):
        return True

    return False


def _is_concrete_unknown_absence(line: str) -> bool:
    """
    Allow unknown player only for explicit count/team absence claims.
    Example: "Eight players set to miss Leeds United vs Chelsea".
    """
    low = _clean_text(line).lower()

    patterns = [
        r"\b\d+\s+players?\s+(?:set to miss|will miss|ruled out|unavailable)",
        r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\s+players?\s+(?:set to miss|will miss|ruled out|unavailable)",
        r"\bseveral players?\s+(?:set to miss|will miss|ruled out|unavailable)",
        r"\bmultiple players?\s+(?:set to miss|will miss|ruled out|unavailable)",
    ]

    return any(re.search(pattern, low) for pattern in patterns)

def _sportsmole_slug(team_name: str) -> str:
    normalized = _normalize_team_name(team_name).lower()
    simple = _normalize_key(normalized)

    if normalized in SPORTSMOLE_TEAM_SLUGS:
        return SPORTSMOLE_TEAM_SLUGS[normalized]
    if simple in SPORTSMOLE_TEAM_SLUGS:
        return SPORTSMOLE_TEAM_SLUGS[simple]

    value = simple
    value = value.replace("&", "and")
    value = re.sub(r"[^a-z0-9\s-]", "", value)
    value = re.sub(r"\s+", "-", value).strip("-")
    return value


def _split_relevant_lines(text: str, limit: int = MAX_LINES_PER_TEAM) -> list[str]:
    cleaned = _clean_text(text)
    if not cleaned:
        return []

    keywords = ABSENCE_KEYWORDS + DOUBTFUL_KEYWORDS + SUSPENSION_KEYWORDS
    chunks = re.split(r"(?<=[.!?])\s+|\s{3,}", cleaned)

    picked = []
    seen = set()

    for chunk in chunks:
        chunk = _clean_text(chunk)
        if len(chunk) < 35:
            continue

        low = chunk.lower()
        if any(keyword in low for keyword in keywords):
            line = chunk[:650].strip()
            key = line.lower()
            if key not in seen:
                seen.add(key)
                picked.append(line)

        if len(picked) >= limit:
            break

    # Если HTML стал одной огромной строкой — режем окна вокруг ключевых слов.
    if len(picked) < 3:
        low_text = cleaned.lower()
        for keyword in keywords:
            start_search = 0
            while True:
                idx = low_text.find(keyword, start_search)
                if idx < 0:
                    break

                start = max(0, idx - 320)
                end = min(len(cleaned), idx + 520)
                window = _clean_text(cleaned[start:end])[:750]
                key = window.lower()

                if len(window) >= 45 and key not in seen:
                    seen.add(key)
                    picked.append(window)

                start_search = idx + len(keyword)

                if len(picked) >= limit:
                    break

            if len(picked) >= limit:
                break

    return picked[:limit]


def _parse_date_to_iso(value: str) -> str:
    raw = str(value or "").strip()
    if not raw:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _guess_player_name(line: str, team_name: str) -> str | None:
    """
    Эвристика. Не пытаемся быть идеальным Opta-провайдером:
    лучше вернуть имя только когда оно похоже на имя игрока.
    """
    text = _clean_text(line)

    # Убираем названия команд, чтобы не ловить Leeds United/Burnley как игрока.
    for alias in _team_aliases(team_name):
        text = re.sub(re.escape(alias), " ", text, flags=re.IGNORECASE)

    # Поддержка имён с акцентами и дефисами.
    pattern = r"\b[A-ZÀ-ÖØ-Þ][a-zÀ-öø-ÿ'’.-]+(?:\s+[A-ZÀ-ÖØ-Þ][a-zÀ-öø-ÿ'’.-]+){1,3}\b"
    candidates = re.findall(pattern, text)

    cleaned_candidates = []
    for candidate in candidates:
        candidate = _clean_text(candidate)
        parts = candidate.split()

        if len(parts) < 2:
            continue

        if any(part in NOISE_NAME_WORDS for part in parts):
            continue

        low = candidate.lower()

        noise_fragments = [
            "sports mole",
            "premier league",
            "championship",
            "google news",
            "team news",
            "injury news",
            "football preview",
            "united states",
        ]
        if any(fragment in low for fragment in noise_fragments):
            continue

        if len(candidate) > 50:
            continue

        cleaned_candidates.append(candidate)

    # CYRILLIC_PLAYER_NAME_EXTRACTION_INSTALLED
    # Try to extract Russian/Cyrillic player names from snippets like:
    # "У Пизы травмированы Даниель Денон, Маттео Трамони..."
    try:
        cyr_candidates = re.findall(
            r"\b[А-ЯЁ][а-яё]+(?:[- ][А-ЯЁ][а-яё]+){0,3}\b",
            line,
        )
        for candidate in cyr_candidates:
            candidate = _clean_text(candidate)
            if not candidate:
                continue
            if candidate not in cleaned_candidates:
                cleaned_candidates.append(candidate)
    except Exception:
        pass

    filtered = []
    for candidate in cleaned_candidates:
        if _looks_like_non_player_candidate(candidate, line):
            continue
        filtered.append(candidate)

    if not filtered:
        return None

    return filtered[0]


def _classify_line(line: str) -> str:
    low = line.lower()

    if any(keyword in low for keyword in SUSPENSION_KEYWORDS):
        return "suspension"

    # Return-only news is not an absence. It can still be useful as raw context,
    # but must not be structured as injured/out.
    if _looks_like_return_only_news(line):
        return "note"

    strong_absence = [
        "ruled out",
        "set to miss",
        "will miss",
        "unavailable",
        "facing spell out",
        "sidelined",
        "out injured",
        "out with",
        "out due to",
        "miss out",
        "missing through injury",
        "absent through injury",
    ]
    if any(keyword in low for keyword in strong_absence):
        return "absence"

    if any(keyword in low for keyword in DOUBTFUL_KEYWORDS):
        return "doubtful"

    weak_injury_uncertainty = [
        "injury concern",
        "injury scare",
        "injury blow",
        "knock",
        "fitness concern",
        "will be assessed",
        "to be assessed",
    ]
    if any(keyword in low for keyword in weak_injury_uncertainty):
        return "doubtful"

    # Generic "injury news" / "injury update" is not enough to mark a player absent.
    generic_injury_news = [
        "injury news",
        "injury update",
        "team news",
        "injury list",
        "suspension list",
    ]
    if any(keyword in low for keyword in generic_injury_news):
        return "note"

    # Body-part injury without explicit absence is uncertainty, not confirmed absence.
    body_part_terms = [
        "hamstring",
        "knee",
        "ankle",
        "calf",
        "thigh",
        "groin",
        "muscle",
    ]
    if any(keyword in low for keyword in body_part_terms):
        return "doubtful"

    if "injured" in low or "sidelined" in low:
        return "absence"

    return "note"


def _make_item(line: str, team_name: str, source: str, url: str | None = None) -> dict:
    status = _classify_line(line)
    name = _guess_player_name(line, team_name)

    return {
        "name": name or "unknown_from_external_text",
        "status": status,
        "source": source,
        "url": url,
        "confidence": "external_unverified",
        "raw_line": _clean_text(line)[:700],
        "note": (
            "Автоматически извлечено из внешнего team-news/injury текста. "
            "Это не подтверждённый официальный lineup report."
        ),
    }


def _fetch_sportsmole_team_lines(team_name: str, opponent_name: str | None, match_name: str) -> list[dict]:
    if not SPORTSMOLE_ENABLED:
        return []

    slug = _sportsmole_slug(team_name)
    if not slug:
        return []

    urls = [
        f"https://www.sportsmole.co.uk/football/{slug}/injury-news.html",
        f"https://www.sportsmole.co.uk/football/{slug}/injury-news/",
    ]

    result = []

    for url in urls:
        try:
            response = HTTP.get(
                url,
                timeout=(1, 2),
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (compatible; QuantBetTeamNewsBot/1.0; "
                        "+https://quantbet.local)"
                    )
                },
            )

            if response.status_code == 404:
                continue

            response.raise_for_status()

            page = response.text or ""
            cleaned = _clean_text(page)
            low = cleaned.lower()

            if "page not found" in low[:1000]:
                continue

            lines = _split_relevant_lines(cleaned)
            for line in lines:
                if not _line_is_relevant_for_team(
                    line,
                    team_name=team_name,
                    opponent_name=opponent_name,
                    source="Sports Mole injury page",
                ):
                    continue

                result.append(
                    {
                        "line": line,
                        "source": "Sports Mole injury page",
                        "url": url,
                    }
                )

            logger.info(
                f"🩺 Universal team-news SportsMole | match={match_name} | "
                f"team={team_name} | slug={slug} | lines={len(lines)}"
            )

            if result:
                break

        except Exception as e:
            logger.warning(
                f"⚠️ Universal team-news SportsMole failed | match={match_name} | "
                f"team={team_name} | url={url} | error={e}"
            )

    return result


def _fetch_google_team_lines(team_name: str, opponent_name: str | None, match_name: str) -> list[dict]:
    if not GOOGLE_ENABLED:
        return []

    aliases = _team_aliases(team_name)
    main = aliases[0] if aliases else team_name
    opponent_aliases = _team_aliases(opponent_name or "")
    opponent = opponent_aliases[0] if opponent_aliases else (opponent_name or "")

    queries = [
        f'"{main}" injury news unavailable doubtful suspended',
        f'"{main}" team news injuries suspensions lineup',
        f'"{main}" "injury news" football',
        f'site:sportsmole.co.uk/football "{main}" "injury news"',
        f'site:premierinjuries.com "{main}" injuries',
    ]

    if opponent:
        queries.insert(0, f'"{main}" "{opponent}" team news injuries suspensions')
        queries.insert(1, f'"{main}" "{opponent}" injury list unavailable doubtful')

    # Spanish/local media queries.
    spanish_queries = [
        f'"{main}" "{opponent}" bajas lesionados sancionados' if opponent else f'"{main}" bajas lesionados sancionados',
        f'"{main}" "{opponent}" convocatoria bajas' if opponent else f'"{main}" convocatoria bajas',
        f'"{main}" bajas lesionados dudas',
        f'"{main}" parte médico lesionados',
        f'"{main}" sancionados bajas',
        f'site:marca.com "{main}" bajas lesionados',
        f'site:as.com "{main}" bajas lesionados',
        f'site:mundodeportivo.com "{main}" lesionados bajas',
        f'site:futbolfantasy.com "{main}" lesionados bajas',
    ]
    queries = queries[:2] + spanish_queries + queries[2:]

    # RUSSIAN_CHAMPIONAT_GOOGLE_QUERIES_INSTALLED
    russian_queries = [
        f'"{main}" "{opponent}" травмы дисквалификации' if opponent else f'"{main}" травмы дисквалификации',
        f'"{main}" "{opponent}" потери составы' if opponent else f'"{main}" потери составы',
        f'"{main}" "{opponent}" не сыграет пропустит' if opponent else f'"{main}" не сыграет пропустит',
        f'"{main}" травмы потери дисквалификации',
        f'"{main}" новости команды травмы',
        f'"{main}" заявка травмы дисквалификация',
        f'site:championat.com "{main}" "{opponent}" травмы' if opponent else f'site:championat.com "{main}" травмы',
        f'site:championat.com "{main}" "{opponent}" дисквалификации' if opponent else f'site:championat.com "{main}" дисквалификации',
        f'site:championat.com "{main}" "{opponent}" потери' if opponent else f'site:championat.com "{main}" потери',
        f'site:championat.com "{main}" состав травмы',
        f'site:sports.ru "{main}" "{opponent}" травмы' if opponent else f'site:sports.ru "{main}" травмы',
        f'site:matchtv.ru "{main}" "{opponent}" травмы' if opponent else f'site:matchtv.ru "{main}" травмы',
    ]
    queries = queries[:2] + russian_queries + queries[2:]

    # TEAM_NEWS_HIGH_PRIORITY_QUERY_ORDER_FIXED
    # Put high-yield queries before broad RU/ES queries, otherwise useful English RSS
    # results can fall outside the query budget.
    high_priority_queries = []

    if opponent:
        high_priority_queries.extend([
            f'"{main}" "{opponent}" team news injuries suspensions',
            f'"{main}" "{opponent}" injury news',
            f'"{main}" "{opponent}" unavailable doubtful suspended',
        ])

    high_priority_queries.extend([
        f'"{main}" "injury news" football',
        f'"{main}" team news injuries suspensions lineup',
        f'"{main}" injury news unavailable doubtful suspended',
        f'"{main}" "injury update"',
    ])

    # Use aliases/local names in queries: Жирона/Мальорка/Пиза/Лечче etc.
    alias_queries = []
    try:
        team_aliases = _team_aliases(team_name)
    except Exception:
        team_aliases = [main]

    try:
        opponent_aliases = _team_aliases(opponent_name) if opponent_name else []
    except Exception:
        opponent_aliases = [opponent] if opponent else []

    alias_team_names = []
    for value in [main] + list(team_aliases or []):
        value = _clean_text(str(value or ""))
        if value and value not in alias_team_names:
            alias_team_names.append(value)

    alias_opponent_names = []
    for value in ([opponent] if opponent else []) + list(opponent_aliases or []):
        value = _clean_text(str(value or ""))
        if value and value not in alias_opponent_names:
            alias_opponent_names.append(value)

    for alias_main in alias_team_names[:6]:
        alias_queries.extend([
            f'"{alias_main}" "injury news" football',
            f'"{alias_main}" травмы дисквалификации',
            f'"{alias_main}" потери составы',
            f'"{alias_main}" не сыграет пропустит',
            f'site:championat.com "{alias_main}" травмы',
            f'site:championat.com "{alias_main}" дисквалификации',
            f'site:championat.com "{alias_main}" потери',
        ])

        for alias_opp in alias_opponent_names[:4]:
            alias_queries.extend([
                f'"{alias_main}" "{alias_opp}" травмы дисквалификации',
                f'"{alias_main}" "{alias_opp}" потери составы',
                f'"{alias_main}" "{alias_opp}" не сыграет пропустит',
                f'site:championat.com "{alias_main}" "{alias_opp}" травмы',
                f'site:championat.com "{alias_main}" "{alias_opp}" дисквалификации',
                f'site:championat.com "{alias_main}" "{alias_opp}" потери',
            ])

    # Deduplicate while preserving order.
    deduped_queries = []
    seen_queries = set()
    for query in high_priority_queries + alias_queries + queries:
        query = _clean_text(str(query or ""))
        if not query:
            continue
        key = query.lower()
        if key in seen_queries:
            continue
        seen_queries.add(key)
        deduped_queries.append(query)

    queries = deduped_queries

    result = []

    for query in queries[:5]:
        try:
            rss_query = f"{query} when:10d"
            url = (
                "https://news.google.com/rss/search?"
                f"q={quote_plus(rss_query)}&hl=en-US&gl=US&ceid=US:en"
            )

            response = HTTP.get(
                url,
                timeout=(1, 2),
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (compatible; QuantBetTeamNewsBot/1.0; "
                        "+https://quantbet.local)"
                    )
                },
            )
            response.raise_for_status()

            root = ET.fromstring(response.content)

            count = 0
            for item in root.findall(".//item")[:8]:
                title = _clean_text(item.findtext("title", ""))
                desc = _clean_text(item.findtext("description", ""))
                link = _clean_text(item.findtext("link", ""))
                pub = _parse_date_to_iso(item.findtext("pubDate", ""))

                source_el = item.find("source")
                source_name = "Google News RSS"
                if source_el is not None and source_el.text:
                    source_name = f"Google News RSS / {_clean_text(source_el.text)}"

                combined = _clean_text(f"{title}. {desc}")
                lines = _split_relevant_lines(combined, limit=4)

                for line in lines:
                    if not _line_is_relevant_for_team(
                        line,
                        team_name=team_name,
                        opponent_name=opponent_name,
                        source=source_name,
                    ):
                        continue

                    result.append(
                        {
                            "line": line,
                            "source": source_name,
                            "url": link,
                            "published_at": pub,
                        }
                    )
                    count += 1

            logger.info(
                f"🩺 Universal team-news Google RSS | match={match_name} | "
                f"team={team_name} | count={count} | query={query}"
            )

            if len(result) >= MAX_LINES_PER_TEAM:
                break

        except Exception as e:
            logger.warning(
                f"⚠️ Universal team-news Google RSS failed | match={match_name} | "
                f"team={team_name} | query={query} | error={e}"
            )

    return result[:MAX_LINES_PER_TEAM]


def _dedupe_items(items: list[dict]) -> list[dict]:
    result = []
    seen = set()

    for item in items:
        name = str(item.get("name") or "").strip().lower()
        raw = str(item.get("raw_line") or "").strip().lower()
        status = str(item.get("status") or "").strip().lower()

        if name and name != "unknown_from_external_text":
            key = (name, status)
        else:
            key = (name, status, raw[:220])

        if key in seen:
            continue

        seen.add(key)
        result.append(item)

    return result


def _build_team_structured(team_name: str, opponent_name: str | None, match_name: str) -> dict:
    raw_lines = []

    raw_lines.extend(_fetch_sportsmole_team_lines(team_name, opponent_name, match_name))
    raw_lines.extend(_fetch_google_team_lines(team_name, opponent_name, match_name))

    absence_items = []
    doubtful_items = []
    suspension_items = []
    note_items = []

    for raw in raw_lines[:MAX_LINES_PER_TEAM]:
        line = raw.get("line") or ""
        item = _make_item(
            line=line,
            team_name=team_name,
            source=raw.get("source") or "external team-news",
            url=raw.get("url"),
        )

        # Do not promote weak/noisy unknown snippets into structured absences.
        is_unknown = item.get("name") == "unknown_from_external_text"
        if is_unknown and item.get("status") in {"absence", "doubtful", "suspension"}:
            if not _is_concrete_unknown_absence(line):
                note_items.append(item)
                continue

        if item["status"] == "suspension":
            suspension_items.append(item)
        elif item["status"] == "doubtful":
            doubtful_items.append(item)
        elif item["status"] == "absence":
            absence_items.append(item)
        else:
            note_items.append(item)

    absence_items = _dedupe_items(absence_items)
    doubtful_items = _dedupe_items(doubtful_items)
    suspension_items = _dedupe_items(suspension_items)
    note_items = _dedupe_items(note_items)

    return {
        "team": team_name,
        "absences": absence_items,
        "doubtful": doubtful_items,
        "suspensions": suspension_items,
        "raw_team_news_lines": [
            {
                "source": raw.get("source"),
                "url": raw.get("url"),
                "line": _clean_text(raw.get("line") or "")[:700],
            }
            for raw in raw_lines[:MAX_LINES_PER_TEAM]
        ],
        "note_items": note_items,
    }



def _override_match_key(value: str) -> str:
    value = _clean_text(value).lower()
    value = value.replace("&", "and")
    value = re.sub(r"\bfc\b", "", value)
    value = re.sub(r"\brcd\b", "", value)
    value = re.sub(r"\bcf\b", "", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def _possible_override_paths() -> list[str]:
    env_path = os.getenv("TEAM_NEWS_OVERRIDES_PATH", "").strip()
    paths = []
    if env_path:
        paths.append(env_path)

    paths.extend([
        "/app/backend/config/team_news_overrides.json",
        "/app/config/team_news_overrides.json",
        "backend/config/team_news_overrides.json",
        "config/team_news_overrides.json",
    ])

    result = []
    seen = set()
    for p in paths:
        if p and p not in seen:
            seen.add(p)
            result.append(p)
    return result


_OVERRIDES_CACHE: dict | None = None
_OVERRIDES_CACHE_TS: float = 0.0


def _load_team_news_overrides() -> dict:
    global _OVERRIDES_CACHE, _OVERRIDES_CACHE_TS

    now_ts = time.time()
    if _OVERRIDES_CACHE is not None and now_ts - _OVERRIDES_CACHE_TS < 60:
        return _OVERRIDES_CACHE

    merged = {"matches": {}}

    for path in _possible_override_paths():
        try:
            if not os.path.exists(path):
                continue

            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)

            if isinstance(data, dict):
                matches = data.get("matches") or {}
                if isinstance(matches, dict):
                    merged["matches"].update(matches)

            logger.info(f"🩺 Loaded team-news overrides from {path}")
        except Exception as e:
            logger.warning(f"⚠️ Failed to load team-news overrides from {path}: {e}")

    _OVERRIDES_CACHE = merged
    _OVERRIDES_CACHE_TS = now_ts
    return merged


def _resolve_override_alias(matches: dict, key: str) -> dict | None:
    item = matches.get(key)
    if not isinstance(item, dict):
        return None

    alias_of = item.get("alias_of")
    if alias_of:
        alias_key = str(alias_of).strip().lower()
        alias_item = matches.get(alias_key)
        if isinstance(alias_item, dict):
            return alias_item

    return item


def _get_match_team_news_override(match_name: str, home_team: str, away_team: str) -> dict | None:
    data = _load_team_news_overrides()
    matches = data.get("matches") or {}
    if not isinstance(matches, dict):
        return None

    raw_keys = [
        _clean_text(match_name).lower(),
        _override_match_key(match_name),
        f"{_clean_text(home_team).lower()} vs {_clean_text(away_team).lower()}",
        f"{_override_match_key(home_team)} vs {_override_match_key(away_team)}",
    ]

    for key in raw_keys:
        if key in matches:
            return _resolve_override_alias(matches, key)

    return None


def _normalize_override_items(items: list | None, team_name: str, default_status: str) -> list[dict]:
    result = []

    if not isinstance(items, list):
        return result

    for item in items:
        if isinstance(item, str):
            name = item.strip()
            raw_line = f"{team_name} manually supplied absence: {name}"
            result.append({
                "name": name,
                "status": default_status,
                "source": "manual_team_news_override",
                "url": None,
                "confidence": "manual_curated_unverified",
                "raw_line": raw_line,
                "note": "Manual team-news override. Treat as curated but not official lineup confirmation.",
            })
            continue

        if isinstance(item, dict):
            name = str(item.get("name") or "").strip()
            if not name:
                continue

            status = str(item.get("status") or default_status).strip() or default_status
            raw_line = str(item.get("raw_line") or f"{team_name} manually supplied team-news item: {name}").strip()

            result.append({
                "name": name,
                "status": status,
                "source": item.get("source") or "manual_team_news_override",
                "url": item.get("url"),
                "confidence": item.get("confidence") or "manual_curated_unverified",
                "reason": item.get("reason"),
                "raw_line": raw_line,
                "note": item.get("note") or "Manual team-news override. Treat as curated but not official lineup confirmation.",
            })

    return result

def get_universal_match_team_news(match_name: str) -> dict:
    """
    Универсальный внешний team-news provider.

    Важно:
    - не является официальным verified lineup provider;
    - не доказывает отсутствие травм, если ничего не найдено;
    - нужен, чтобы LLM не делал ложный вывод "потерь нет" при пустом structured context.
    """
    if not TEAM_NEWS_ENABLED:
        return {
            "team_news_found": False,
            "team_news_source": None,
            "team_news_confidence": "disabled",
            "team_news_note": "Universal team-news provider disabled.",
        }

    cache_key = _clean_text(match_name).lower()
    now_ts = time.time()

    if cache_key in _CACHE and cache_key in _CACHE_TIME:
        if now_ts - _CACHE_TIME[cache_key] < CACHE_TTL_SECONDS:
            return _CACHE[cache_key]

    teams = _extract_teams(match_name)

    if len(teams) < 2:
        result = {
            "team_news_found": False,
            "team_news_source": None,
            "team_news_confidence": "unknown",
            "team_news_note": "Cannot extract two teams from match_name.",
        }
        _CACHE[cache_key] = result
        _CACHE_TIME[cache_key] = now_ts
        return result

    home_team, away_team = teams[0], teams[1]

    home = _build_team_structured(home_team, away_team, match_name)
    away = _build_team_structured(away_team, home_team, match_name)

    home_absences = home["absences"]
    away_absences = away["absences"]
    home_doubtful = home["doubtful"]
    away_doubtful = away["doubtful"]
    home_suspensions = home["suspensions"]
    away_suspensions = away["suspensions"]

    override_items_count = 0
    override_data = _get_match_team_news_override(match_name, home_team, away_team)

    if isinstance(override_data, dict):
        override_home_absences = _normalize_override_items(override_data.get("home_absences"), home_team, "absence")
        override_away_absences = _normalize_override_items(override_data.get("away_absences"), away_team, "absence")
        override_home_doubtful = _normalize_override_items(override_data.get("home_doubtful"), home_team, "doubtful")
        override_away_doubtful = _normalize_override_items(override_data.get("away_doubtful"), away_team, "doubtful")
        override_home_suspensions = _normalize_override_items(override_data.get("home_suspensions"), home_team, "suspension")
        override_away_suspensions = _normalize_override_items(override_data.get("away_suspensions"), away_team, "suspension")

        override_items_count = (
            len(override_home_absences)
            + len(override_away_absences)
            + len(override_home_doubtful)
            + len(override_away_doubtful)
            + len(override_home_suspensions)
            + len(override_away_suspensions)
        )

        home_absences = _dedupe_items(home_absences + override_home_absences)
        away_absences = _dedupe_items(away_absences + override_away_absences)
        home_doubtful = _dedupe_items(home_doubtful + override_home_doubtful)
        away_doubtful = _dedupe_items(away_doubtful + override_away_doubtful)
        home_suspensions = _dedupe_items(home_suspensions + override_home_suspensions)
        away_suspensions = _dedupe_items(away_suspensions + override_away_suspensions)

        logger.info(
            f"🩺 Team-news override applied | match={match_name} | "
            f"home={home_team} | away={away_team} | override_items={override_items_count}"
        )

    total_items = (
        len(home_absences)
        + len(away_absences)
        + len(home_doubtful)
        + len(away_doubtful)
        + len(home_suspensions)
        + len(away_suspensions)
    )

    raw_line_count = len(home["raw_team_news_lines"]) + len(away["raw_team_news_lines"])

    result = {
        "team_news_found": bool(total_items or raw_line_count),
        "team_news_source": "universal_external_team_news",
        "team_news_confidence": "manual_curated_unverified" if override_items_count > 0 else "external_unverified",
        "team_news_no_absences_confirmed": False,
        "team_news_note": (
            "External automatic team-news/injury extraction from Sports Mole/Google News. "
            "Use as external context, not as official confirmed lineup. "
            "If no item is found, this does not mean there are no absences."
        ),
        "home_team": home_team,
        "away_team": away_team,
        "home_absences": home_absences,
        "away_absences": away_absences,
        "home_doubtful": home_doubtful,
        "away_doubtful": away_doubtful,
        "home_suspensions": home_suspensions,
        "away_suspensions": away_suspensions,
        "raw_team_news": {
            "home": home["raw_team_news_lines"],
            "away": away["raw_team_news_lines"],
        },
        "team_news_provider_debug": {
            "home_raw_lines": len(home["raw_team_news_lines"]),
            "away_raw_lines": len(away["raw_team_news_lines"]),
            "total_structured_items": total_items,
            "override_items": override_items_count,
        },
    }

    logger.info(
        f"🩺 Universal team-news result | match={match_name} | "
        f"home={home_team} | away={away_team} | total_items={total_items} | "
        f"home_raw={len(home['raw_team_news_lines'])} | away_raw={len(away['raw_team_news_lines'])}"
    )

    _CACHE[cache_key] = result
    _CACHE_TIME[cache_key] = now_ts
    return result



# FAST_MANUAL_TEAM_NEWS_OVERRIDE_FIRST_INSTALLED
# Important: manual overrides must be returned before Google RSS lookups.
# Otherwise matches with curated injury lists can still timeout on external search.
try:
    _qb_original_get_universal_match_team_news = get_universal_match_team_news
except NameError:
    _qb_original_get_universal_match_team_news = None


def _qb_parse_match_teams_for_override(match_name: str) -> tuple[str, str]:
    value = str(match_name or "").strip()

    separators = [
        " vs ",
        " v ",
        " - ",
        " — ",
        " – ",
        " против ",
    ]

    low = value.lower()

    for sep in separators:
        idx = low.find(sep)
        if idx >= 0:
            home = value[:idx].strip()
            away = value[idx + len(sep):].strip()
            if home and away:
                return home, away

    return value, ""


def _qb_fast_manual_override_response(match_name: str) -> dict | None:
    try:
        home_team, away_team = _qb_parse_match_teams_for_override(match_name)

        override_data = _get_match_team_news_override(match_name, home_team, away_team)

        if not isinstance(override_data, dict):
            return None

        home_team = str(override_data.get("home_team") or home_team or "Home team")
        away_team = str(override_data.get("away_team") or away_team or "Away team")

        home_absences = _normalize_override_items(override_data.get("home_absences"), home_team, "absence")
        away_absences = _normalize_override_items(override_data.get("away_absences"), away_team, "absence")
        home_doubtful = _normalize_override_items(override_data.get("home_doubtful"), home_team, "doubtful")
        away_doubtful = _normalize_override_items(override_data.get("away_doubtful"), away_team, "doubtful")
        home_suspensions = _normalize_override_items(override_data.get("home_suspensions"), home_team, "suspension")
        away_suspensions = _normalize_override_items(override_data.get("away_suspensions"), away_team, "suspension")

        home_absences = _dedupe_items(home_absences)
        away_absences = _dedupe_items(away_absences)
        home_doubtful = _dedupe_items(home_doubtful)
        away_doubtful = _dedupe_items(away_doubtful)
        home_suspensions = _dedupe_items(home_suspensions)
        away_suspensions = _dedupe_items(away_suspensions)

        total_items = (
            len(home_absences)
            + len(away_absences)
            + len(home_doubtful)
            + len(away_doubtful)
            + len(home_suspensions)
            + len(away_suspensions)
        )

        if total_items <= 0:
            return None

        logger.info(
            f"🩺 Fast manual team-news override returned before RSS | "
            f"match={match_name} | home={home_team} | away={away_team} | items={total_items}"
        )

        return {
            "team_news_found": True,
            "team_news_source": "manual_team_news_override",
            "team_news_confidence": "manual_curated_unverified",
            "home_team": home_team,
            "away_team": away_team,
            "home_absences": home_absences,
            "home_doubtful": home_doubtful,
            "home_suspensions": home_suspensions,
            "away_absences": away_absences,
            "away_doubtful": away_doubtful,
            "away_suspensions": away_suspensions,
            "raw_home_lines": [],
            "raw_away_lines": [],
            "team_news_provider_debug": {
                "fast_manual_override": True,
                "home_raw_lines": 0,
                "away_raw_lines": 0,
                "total_structured_items": total_items,
                "override_items": total_items,
            },
        }

    except Exception as e:
        logger.warning(f"⚠️ Fast manual team-news override failed | match={match_name} | error={e}")
        return None


def get_universal_match_team_news(match_name: str) -> dict:
    fast_override = _qb_fast_manual_override_response(match_name)

    if isinstance(fast_override, dict):
        return fast_override

    if _qb_original_get_universal_match_team_news is None:
        return {
            "team_news_found": False,
            "team_news_source": "unavailable",
            "team_news_confidence": "none",
            "home_absences": [],
            "home_doubtful": [],
            "home_suspensions": [],
            "away_absences": [],
            "away_doubtful": [],
            "away_suspensions": [],
            "raw_home_lines": [],
            "raw_away_lines": [],
            "team_news_provider_debug": {
                "error": "original get_universal_match_team_news unavailable"
            },
        }

    return _qb_original_get_universal_match_team_news(match_name)
