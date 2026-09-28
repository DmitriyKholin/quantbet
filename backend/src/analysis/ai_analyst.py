import re
import json
import hashlib
from datetime import datetime, timedelta, timezone
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from src.config import settings
from src.db.database import SessionLocal
from src.db.models import LLMCache
from src.integrations.api_clients import NewsAPIClient, OpenRouterClient
from src.utils.logger import logger
from src.integrations.team_news_provider import get_universal_match_team_news

MODEL_NAME = "openai/gpt-4o-mini"
CACHE_TTL_HOURS = 6
MAX_CONTEXT_JSON_LEN = 2500

news_client = NewsAPIClient()
ai_client = OpenRouterClient()


class LLMResponseSchema(BaseModel):
    injuries_risk: str
    uncertainty_score: float
    detailed_reason: str
    source_count: int
    confidence_score: float
    lineup_confirmed: bool
    news_freshness_hours: int


def _safe_serialize_context(extra_context: dict | None) -> str:
    if not extra_context:
        return "{}"
    try:
        return json.dumps(extra_context, ensure_ascii=False, indent=2, default=str)
    except Exception:
        try:
            fallback = {str(k): str(v) for k, v in extra_context.items()}
            return json.dumps(fallback, ensure_ascii=False, indent=2)
        except Exception:
            return "{}"


def _normalize_match_date(match_date: datetime | str | None) -> str:
    if match_date is None:
        return "unknown_date"
    if isinstance(match_date, datetime):
        return match_date.strftime("%Y-%m-%d")
    try:
        return str(match_date)[:10]
    except Exception:
        return "unknown_date"


def _get_fallback_response(reason: str, cache_status: str = "error") -> dict:
    return {
        "injuries_risk": "unknown",
        "uncertainty_score": 0.5,
        "detailed_reason": reason,
        "source_count": 0,
        "confidence_score": 0.0,
        "lineup_confirmed": False,
        "news_freshness_hours": 999,
        "cache_status": cache_status,
    }


def _compact_cache_context(extra_context: dict | None) -> dict:
    if not extra_context or not isinstance(extra_context, dict):
        return {}

    context_type = str(extra_context.get("context_type", "")).strip()

    if context_type == "match_analysis":
        return {
            "context_type": "match_analysis",
            "match_id": extra_context.get("match_id"),
            "league_code": extra_context.get("league_code"),
            "match_date": _normalize_match_date(extra_context.get("match_date")),
            "prob_1": round(float(extra_context.get("prob_1", 0.0)), 1) if extra_context.get("prob_1") is not None else None,
            "prob_x": round(float(extra_context.get("prob_x", 0.0)), 1) if extra_context.get("prob_x") is not None else None,
            "prob_2": round(float(extra_context.get("prob_2", 0.0)), 1) if extra_context.get("prob_2") is not None else None,
            "home_xg": round(float(extra_context.get("home_xg", 0.0)), 2) if extra_context.get("home_xg") is not None else None,
            "away_xg": round(float(extra_context.get("away_xg", 0.0)), 2) if extra_context.get("away_xg") is not None else None,
            "btts_yes": round(float(extra_context.get("btts_yes", 0.0)), 1) if extra_context.get("btts_yes") is not None else None,
            "over_25": round(float(extra_context.get("over_25", 0.0)), 1) if extra_context.get("over_25") is not None else None,
        }

    if context_type == "value_bet":
        return {
            "context_type": "value_bet",
            "match_id": extra_context.get("match_id"),
            "league_code": extra_context.get("league_code"),
            "available_odd": round(float(extra_context.get("available_odd", 0.0)), 3) if extra_context.get("available_odd") is not None else None,
            "final_prob": round(float(extra_context.get("final_prob", 0.0)), 4) if extra_context.get("final_prob") is not None else None,
            "edge": round(float(extra_context.get("edge", 0.0)), 4) if extra_context.get("edge") is not None else None,
            "bet_type": extra_context.get("bet_type"),
        }

    compact = {}
    for key in ["context_type", "match_id", "league_code"]:
        if key in extra_context:
            compact[key] = extra_context.get(key)
    return compact


def _build_prompt_context(extra_context: dict | None) -> str:
    raw = _safe_serialize_context(extra_context)
    if len(raw) <= MAX_CONTEXT_JSON_LEN:
        return raw
    return raw[:MAX_CONTEXT_JSON_LEN] + "\n... [context truncated]"


def _get_cache_key(
    match_name: str,
    bet_type: str,
    match_date: datetime | str | None = None,
    extra_context: dict | None = None,
    news_data: dict | None = None,
) -> str:
    date_str = _normalize_match_date(match_date)
    compact_context = _compact_cache_context(extra_context)
    context_payload = json.dumps(compact_context, ensure_ascii=False, sort_keys=True, default=str)

    news_payload = {
        "context": str((news_data or {}).get("context", "")).strip(),
        "source_count": int((news_data or {}).get("source_count", 0) or 0),
        "freshness_hours": int((news_data or {}).get("freshness_hours", 999) or 999),
    }
    news_payload_json = json.dumps(news_payload, ensure_ascii=False, sort_keys=True, default=str)
    news_hash = hashlib.md5(news_payload_json.encode("utf-8")).hexdigest()

    raw_key = f"{match_name}_{bet_type}_{date_str}_{MODEL_NAME}_newsapi_{context_payload}_{news_hash}".encode("utf-8")
    return hashlib.md5(raw_key).hexdigest()


def _build_low_context_instruction(news_data: dict) -> str:
    source_count = int(news_data.get("source_count", 0) or 0)
    freshness_hours = int(news_data.get("freshness_hours", 999) or 999)

    if source_count <= 0:
        return """
ДОПОЛНИТЕЛЬНОЕ ОГРАНИЧЕНИЕ:
Свежих подтвержденных источников нет. Запрещено делать конкретные утверждения о:
- текущем тренере,
- подтвержденных травмах,
- внутренних конфликтах,
- точной кадровой ситуации,
если этого нет во входном контексте.
Не пиши, что кадровая ситуация стабильна или равная: отсутствие источников означает неопределённость, а не отсутствие проблем.
Пиши осторожно, через вероятностные формулировки. Не выдумывай факты.
"""
    if source_count <= 2 or freshness_hours > 72:
        return """
ДОПОЛНИТЕЛЬНОЕ ОГРАНИЧЕНИЕ:
Новостной фон ограничен или недостаточно свежий. Избегай слишком конкретных утверждений о:
- текущем тренере,
- статусе игроков,
- внутренней атмосфере,
если это прямо не подтверждено переданными новостями.
Не достраивай факты по памяти модели.
"""
    return ""


def _extract_news_signals(news_data: dict, match_name: str = "") -> dict:
    context = str((news_data or {}).get("context", "") or "")
    lines = [line.strip() for line in context.splitlines() if line.strip()]

    team_1 = ""
    team_2 = ""
    if " vs " in match_name:
        parts = match_name.split(" vs ", 1)
        team_1 = parts[0].strip()
        team_2 = parts[1].strip()

    injury_keywords = [
        "injury",
        "injured",
        "injuries",
        "hamstring",
        "ankle",
        "knee",
        "muscle",
        "groin",
        "knock",
        "fitness test",
        "fit enough",
        "ruled out",
        "ruled him out",
        "ruled her out",
        "out injured",
        "sidelined",
        "sideline",
        "set to miss",
        "will miss",
        "misses the match",
        "miss the match",
        "miss out",
        "misses out",
        "absence",
        "absent through injury",
        "absent with",
        "doubtful",
        "major doubt",
        "fitness concern",
        "not available due to injury",
        "returns from injury",
        "back from injury",
        "will be without",
    ]

    suspension_keywords = [
        "suspension",
        "suspended",
        "ban",
        "banned",
        "serving a ban",
        "one-match ban",
        "two-match ban",
        "disciplinary suspension",
        "misses through suspension",
        "will miss through suspension",
        "yellow-card accumulation",
        "yellow card accumulation",
        "accumulation of yellow cards",
        "red card",
        "sent off",
    ]

    lineup_keywords = [
        "starting xi",
        "predicted xi",
        "predicted lineup",
        "predicted line-up",
        "line-up",
        "lineup",
        "squad",
        "selection",
        "rotation",
        "rotated",
        "rested",
        "bench",
    ]

    coach_keywords = [
        "head coach",
        "manager",
        "coach",
        "trainer",
        "appointment",
        "interim",
        "sacked",
        "dismissed",
    ]

    noise_keywords = [
        "transfer",
        "transfer plans",
        "summer plans",
        "summer transfer",
        "sell",
        "selling",
        "sale",
        "bid",
        "offer",
        "offers",
        "target",
        "interest",
        "interested",
        "future",
        "contract",
        "extension",
        "market",
        "radar",
        "next manager",
        "manager search",
        "takeover",
    ]

    lineup_noise_keywords = [
        "how should",
        "you choose",
        "predicted",
    ]

    def team_aliases(team: str) -> list[str]:
        team = (team or "").strip().lower()
        aliases = set()
        if team:
            aliases.add(team)

        simplified = team.replace(" fc", "").replace(" football club", "").strip()
        if simplified:
            aliases.add(simplified)

        if "manchester united" in simplified:
            aliases.update([
                "manchester united",
                "man united",
                "man utd",
                "red devils",
            ])

        if "chelsea" in simplified:
            aliases.update([
                "chelsea",
                "blues",
            ])

        return [a for a in aliases if a]

    team_1_aliases = team_aliases(team_1)
    team_2_aliases = team_aliases(team_2)

    def line_mentions_team(line: str, aliases: list[str]) -> bool:
        low = line.lower()
        return any(alias in low for alias in aliases)

    def is_noise_for_availability(line: str) -> bool:
        low = line.lower()
        return any(k in low for k in noise_keywords)

    def normalize_line(line: str) -> str:
        return re.sub(r"\s+", " ", line).strip()[:300]

    def pick_lines(
        keywords: list[str],
        limit: int = 5,
        aliases: list[str] | None = None,
        reject_noise: bool = False,
        extra_reject_keywords: list[str] | None = None,
    ) -> list[str]:
        result = []
        seen = set()

        for line in lines:
            low = line.lower()

            if aliases and not line_mentions_team(line, aliases):
                continue

            if reject_noise and is_noise_for_availability(line):
                continue

            if extra_reject_keywords and any(k in low for k in extra_reject_keywords):
                continue

            if any(k in low for k in keywords):
                normalized = normalize_line(line)
                if normalized not in seen:
                    seen.add(normalized)
                    result.append(normalized)

            if len(result) >= limit:
                break

        return result

    def build_team_block(aliases: list[str]) -> dict:
        injuries = pick_lines(
            injury_keywords,
            limit=6,
            aliases=aliases,
            reject_noise=True,
            extra_reject_keywords=["starting xi", "predicted xi", "predicted lineup", "how should", "you choose"],
        )

        suspensions = pick_lines(
            suspension_keywords,
            limit=4,
            aliases=aliases,
            reject_noise=True,
        )

        lineup = pick_lines(
            lineup_keywords,
            limit=4,
            aliases=aliases,
            reject_noise=False,
            extra_reject_keywords=lineup_noise_keywords,
        )

        coach = pick_lines(
            coach_keywords,
            limit=3,
            aliases=aliases,
            reject_noise=False,
        )

        return {
            "injuries": injuries,
            "suspensions": suspensions,
            "lineup": lineup,
            "coach": coach,
        }

    return {
        "team_1_name": team_1,
        "team_2_name": team_2,
        "team_1": build_team_block(team_1_aliases),
        "team_2": build_team_block(team_2_aliases),
        "general": {
            "injuries": pick_lines(
                injury_keywords,
                limit=6,
                reject_noise=True,
                extra_reject_keywords=["starting xi", "predicted xi", "predicted lineup", "how should", "you choose"],
            ),
            "suspensions": pick_lines(
                suspension_keywords,
                limit=4,
                reject_noise=True,
            ),
            "lineup": pick_lines(
                lineup_keywords,
                limit=4,
                extra_reject_keywords=lineup_noise_keywords,
            ),
            "coach": pick_lines(
                coach_keywords,
                limit=3,
            ),
        },
    }


def _format_news_signals(signals: dict) -> str:
    def fmt(title: str, items: list[str]) -> str:
        if not items:
            return f"{title}: нет явных подтвержденных сигналов"
        return title + ":\n- " + "\n- ".join(items)

    team_1_name = signals.get("team_1_name") or "Команда 1"
    team_2_name = signals.get("team_2_name") or "Команда 2"
    team_1 = signals.get("team_1", {}) or {}
    team_2 = signals.get("team_2", {}) or {}
    general = signals.get("general", {}) or {}

    sections = [
        f"=== СИГНАЛЫ ПО КОМАНДЕ: {team_1_name} ===",
        fmt("ТРАВМЫ / ПОТЕРИ", team_1.get("injuries", [])),
        fmt("ДИСКВАЛИФИКАЦИИ", team_1.get("suspensions", [])),
        fmt("СОСТАВ / РОТАЦИЯ", team_1.get("lineup", [])),
        fmt("ТРЕНЕРСКИЙ ФОН", team_1.get("coach", [])),

        f"=== СИГНАЛЫ ПО КОМАНДЕ: {team_2_name} ===",
        fmt("ТРАВМЫ / ПОТЕРИ", team_2.get("injuries", [])),
        fmt("ДИСКВАЛИФИКАЦИИ", team_2.get("suspensions", [])),
        fmt("СОСТАВ / РОТАЦИЯ", team_2.get("lineup", [])),
        fmt("ТРЕНЕРСКИЙ ФОН", team_2.get("coach", [])),

        "=== ОБЩИЕ СИГНАЛЫ ИЗ НОВОСТЕЙ ===",
        fmt("ОБЩИЕ ТРАВМЫ / ПОТЕРИ", general.get("injuries", [])),
        fmt("ОБЩИЕ ДИСКВАЛИФИКАЦИИ", general.get("suspensions", [])),
        fmt("ОБЩИЙ СОСТАВ / РОТАЦИЯ", general.get("lineup", [])),
        fmt("ОБЩИЙ ТРЕНЕРСКИЙ ФОН", general.get("coach", [])),
    ]

    return "\n\n".join(sections)

def _sanitize_reason_text(text: str, match_name: str, news_data: dict) -> str:
    if not text:
        return text

    cleaned = str(text).strip()
    match_lower = str(match_name or "").lower()
    source_count = int((news_data or {}).get("source_count", 0) or 0)
    freshness_hours = int((news_data or {}).get("freshness_hours", 999) or 999)

    suspicious_replacements = []

    if "liverpool" in match_lower and re.search(r"\bклопп\w*\b", cleaned, flags=re.IGNORECASE):
        suspicious_replacements.append((r"\bкоманд[аы]\s+клопп\w*\b", "ливерпульская команда"))
        suspicious_replacements.append((r"\bу\s+клопп\w*\b", "у команды"))
        suspicious_replacements.append((r"\bтренер\w*\s+клопп\w*\b", "тренерский штаб"))
        suspicious_replacements.append((r"\bклопп\w*\b", "тренерский штаб"))

    if source_count <= 1 or freshness_hours > 96:
        suspicious_replacements.extend([
            (r"\bточно известно, что\b", "по имеющемуся фону можно предположить, что"),
            (r"\bочевидно, что\b", "скорее можно ожидать, что"),
            (r"\bбезусловно\b", "вероятно"),
            (r"\bоднозначно\b", "скорее всего"),
        ])

    for pattern, replacement in suspicious_replacements:
        cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)

    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned



def _guard_unconfirmed_absence_claims(text: str, extra_context: dict | None = None) -> str:
    """
    If backend did not provide structured team-news data, the LLM must not claim
    that teams have no injuries/suspensions/losses.
    """
    if not text:
        return text

    ctx = extra_context or {}
    if not isinstance(ctx, dict):
        ctx = {}

    team_news = ctx.get("team_news_context") or {}
    if not isinstance(team_news, dict):
        team_news = {}

    keys = [
        "home_absences",
        "away_absences",
        "home_doubtful",
        "away_doubtful",
        "home_suspensions",
        "away_suspensions",
        "staff_absences",
    ]

    has_structured_items = False
    for key in keys:
        value = team_news.get(key)
        if value is None:
            value = ctx.get(key)
        if isinstance(value, list) and len(value) > 0:
            has_structured_items = True
            break

    no_absences_confirmed = bool(
        team_news.get("team_news_no_absences_confirmed")
        or ctx.get("team_news_no_absences_confirmed")
    )
    lineup_confirmed = bool(ctx.get("lineup_confirmed") or team_news.get("lineup_confirmed"))

    # Only an explicit no-absences confirmation may allow "no losses" wording.
    # External team_news_source alone is not enough: absence of found items is not proof of no injuries.
    if no_absences_confirmed and lineup_confirmed and not has_structured_items:
        return text

    replacement = (
        "Верифицированный структурированный список травм, дисквалификаций и отсутствующих "
        "для этого матча во входных данных не подтверждён; это не доказывает отсутствие потерь, "
        "а повышает неопределённость по составам."
    )

    patterns = [
        r"[^.?!]*без явных кадровых потерь[^.?!]*[.?!]",
        r"[^.?!]*без значительных кадровых потерь[^.?!]*[.?!]",
        r"[^.?!]*нет значительных потерь[^.?!]*[.?!]",
        r"[^.?!]*нет явных потерь[^.?!]*[.?!]",
        r"[^.?!]*нет явных кадровых потерь[^.?!]*[.?!]",
        r"[^.?!]*нет кадровых потерь[^.?!]*[.?!]",
        r"[^.?!]*нет существенных кадровых потерь[^.?!]*[.?!]",
        r"[^.?!]*нет значимых кадровых потерь[^.?!]*[.?!]",
        r"[^.?!]*нет подтвержденных кадровых потерь[^.?!]*[.?!]",
        r"[^.?!]*нет подтверждённых кадровых потерь[^.?!]*[.?!]",
        r"[^.?!]*в полной боевой готовности[^.?!]*[.?!]",
        r"[^.?!]*полной боевой готовности[^.?!]*[.?!]",
        r"[^.?!]*полная боевая готовность[^.?!]*[.?!]",
        r"[^.?!]*готов[аы]? выставить сильнейший состав[^.?!]*[.?!]",
        r"[^.?!]*готов[аы]? выставить сильнейшие составы[^.?!]*[.?!]",
        r"[^.?!]*несмотря на отсутствие явных потерь[^.?!]*[.?!]",
        r"[^.?!]*отсутствие явных потерь у обеих команд[^.?!]*[.?!]",
        r"[^.?!]*обе команды подходят без[^.?!]*потерь[^.?!]*[.?!]",
        r"[^.?!]*не имеет травмированных или дисквалифицированных игроков[^.?!]*[.?!]",
        r"[^.?!]*ни одна из команд не имеет травмированных или дисквалифицированных игроков[^.?!]*[.?!]",
        r"[^.?!]*позволяет им выставить сильнейшие составы[^.?!]*[.?!]",
        r"[^.?!]*команды подходят к игре в сильнейших составах[^.?!]*[.?!]",
        r"[^.?!]*стабильн\w*\s+кадров\w*\s+ситуац[^.?!]*[.?!]",
        r"[^.?!]*обе команды находятся в стабильной кадровой ситуации[^.?!]*[.?!]",
        r"[^.?!]*обе команды в стабильной кадровой ситуации[^.?!]*[.?!]",
        r"[^.?!]*относительно стабильной кадровой ситуации[^.?!]*[.?!]",
        r"[^.?!]*это означает,?\s+что\s+ни одна из команд[^.?!]*(?:травм|дисквалификац|серь[её]зн)[^.?!]*[.?!]",
        r"[^.?!]*ни одна из команд\s+не\s+сталкивается[^.?!]*(?:травм|дисквалификац|потер)[^.?!]*[.?!]",
        r"[^.?!]*выставить наиболее сильн\w*\s+состав[^.?!]*[.?!]",
        r"[^.?!]*могут выставить свои сильнейшие составы[^.?!]*[.?!]",
        r"[^.?!]*позволяет обеим командам выставить[^.?!]*состав[^.?!]*[.?!]",
        r"[^.?!]*учитывая отсутствие значительных кадровых потерь[^.?!]*[.?!]",
        r"[^.?!]*отсутствие значительных кадровых потерь[^.?!]*[.?!]",
    ]

    changed = False
    for pat in patterns:
        new_text = re.sub(pat, replacement + " ", text, flags=re.IGNORECASE)
        if new_text != text:
            text = new_text
            changed = True

    if changed:
        # remove duplicated replacement if several patterns matched
        text = re.sub(r"(" + re.escape(replacement) + r"\s*){2,}", replacement + " ", text)

    return text.strip()


def _normalize_response_fields(data: dict) -> dict:
    try:
        uncertainty = float(data.get("uncertainty_score", 0.5))
    except Exception:
        uncertainty = 0.5
    uncertainty = max(0.0, min(1.0, uncertainty))

    try:
        confidence = float(data.get("confidence_score", 0.0))
    except Exception:
        confidence = 0.0
    confidence = max(0.0, min(1.0, confidence))

    injuries_risk = str(data.get("injuries_risk", "unknown")).strip().lower()
    if injuries_risk not in {"low", "medium", "high", "unknown"}:
        injuries_risk = "unknown"

    lineup_confirmed = bool(data.get("lineup_confirmed", False))

    detailed_reason = str(data.get("detailed_reason", "")).strip()
    if not detailed_reason:
        detailed_reason = "Контекст матча оценен ограниченно: подтвержденных факторов недостаточно для глубокой аналитики."

    data["uncertainty_score"] = uncertainty
    data["confidence_score"] = confidence
    data["injuries_risk"] = injuries_risk
    data["lineup_confirmed"] = lineup_confirmed
    data["detailed_reason"] = detailed_reason
    return data



def _merge_universal_team_news_context(match_name: str, extra_context: dict | None) -> dict:
    """
    Adds universal external team-news/injury context into extra_context.

    Existing structured fields are preserved and supplemented, not blindly overwritten.
    This makes home_absences/away_absences available for any match, not only manual fixtures.
    """
    ctx = dict(extra_context or {})

    try:
        provider_data = get_universal_match_team_news(match_name)
    except Exception as e:
        logger.warning(f"⚠️ Universal team-news provider failed | match={match_name} | error={e}")
        return ctx

    if not isinstance(provider_data, dict):
        return ctx

    team_news = ctx.get("team_news_context") or {}
    if not isinstance(team_news, dict):
        team_news = {}

    list_keys = [
        "home_absences",
        "away_absences",
        "home_doubtful",
        "away_doubtful",
        "home_suspensions",
        "away_suspensions",
    ]

    def item_key(item):
        if isinstance(item, dict):
            return (
                str(item.get("name") or "").strip().lower(),
                str(item.get("status") or "").strip().lower(),
                str(item.get("raw_line") or "").strip().lower()[:160],
            )
        return str(item).strip().lower()

    def merge_lists(existing, incoming):
        result = []
        seen = set()

        for item in (existing or []):
            key = item_key(item)
            if key and key not in seen:
                seen.add(key)
                result.append(item)

        for item in (incoming or []):
            key = item_key(item)
            if key and key not in seen:
                seen.add(key)
                result.append(item)

        return result

    for key in list_keys:
        merged = merge_lists(team_news.get(key) or ctx.get(key) or [], provider_data.get(key) or [])
        if merged:
            team_news[key] = merged
            ctx[key] = merged

    # Preserve existing source, but add universal provider metadata.
    team_news.setdefault("team_news_source", provider_data.get("team_news_source"))
    team_news.setdefault("team_news_confidence", provider_data.get("team_news_confidence"))
    team_news.setdefault("team_news_no_absences_confirmed", False)
    team_news.setdefault("team_news_note", provider_data.get("team_news_note"))
    team_news.setdefault("home_team", provider_data.get("home_team"))
    team_news.setdefault("away_team", provider_data.get("away_team"))

    if provider_data.get("raw_team_news"):
        existing_raw = team_news.get("raw_team_news") or {}
        if not isinstance(existing_raw, dict):
            existing_raw = {}
        incoming_raw = provider_data.get("raw_team_news") or {}
        existing_raw.setdefault("home", incoming_raw.get("home") or [])
        existing_raw.setdefault("away", incoming_raw.get("away") or [])
        team_news["raw_team_news"] = existing_raw

    if provider_data.get("team_news_provider_debug"):
        team_news["team_news_provider_debug"] = provider_data.get("team_news_provider_debug")

    ctx["team_news_context"] = team_news
    ctx.setdefault("team_news_source", team_news.get("team_news_source"))
    ctx.setdefault("team_news_confidence", team_news.get("team_news_confidence"))
    ctx.setdefault("team_news_no_absences_confirmed", False)

    return ctx

def analyze_with_llm(
    match_name: str,
    bet_type: str,
    match_date: datetime | str | None = None,
    refresh_forced: bool = False,
    extra_context: dict | None = None,
    request_meta: dict | None = None,
) -> dict:
    if not settings.OPENROUTER_API_KEY:
        return _get_fallback_response("LLM отключена (нет API ключа).", cache_status="disabled")

    news_data = news_client.fetch_latest_news(match_name)
    news_signals = _extract_news_signals(news_data, match_name=match_name)

    # Universal external team-news/injury layer.
    # Must happen before cache_key, otherwise old empty-context cache can be reused.
    extra_context = _merge_universal_team_news_context(match_name, extra_context)
    try:
        extra_context = _qb_force_team_news_mandatory_summary(match_name, extra_context)
    except Exception:
        pass

    news_signal_block = _format_news_signals(news_signals)
    cache_key = _get_cache_key(
        match_name,
        bet_type,
        match_date,
        extra_context,
        news_data={
            **news_data,
            "signals": news_signals,
        },
    )

    if not refresh_forced:
        with SessionLocal() as db:
            cached = db.query(LLMCache).filter(LLMCache.cache_key == cache_key).first()
            if cached:
                if (datetime.now(timezone.utc) - cached.created_at) < timedelta(hours=CACHE_TTL_HOURS):
                    cached_data = dict(cached.response_data or {})
                    cached_data["cache_status"] = "cached"
                    request_meta = request_meta or {}
                    req_user_email = request_meta.get("user_email", "unknown")
                    req_user_id = request_meta.get("user_id", "unknown")
                    req_endpoint = request_meta.get("endpoint", "unknown")
                    req_match_id = request_meta.get("match_id", extra_context.get("match_id") if isinstance(extra_context, dict) else "unknown")
                    logger.info(
                        f"🧠 LLM cache hit | user={req_user_email} | user_id={req_user_id} | endpoint={req_endpoint} | "
                        f"match_id={req_match_id} | match={match_name} | bet_type={bet_type} | model={MODEL_NAME} | "
                        f"source_count={news_data.get('source_count', 0)} | freshness_hours={news_data.get('freshness_hours', 999)}"
                    )
                    return cached_data
                db.delete(cached)
                db.commit()
    context_json = _build_prompt_context(extra_context)
    low_context_instruction = _build_low_context_instruction(news_data)

    request_meta = request_meta or {}
    req_user_email = request_meta.get("user_email", "unknown")
    req_user_id = request_meta.get("user_id", "unknown")
    req_endpoint = request_meta.get("endpoint", "unknown")
    req_match_id = request_meta.get("match_id", extra_context.get("match_id") if isinstance(extra_context, dict) else "unknown")

    logger.info(
        f"🧠 LLM fresh call | user={req_user_email} | user_id={req_user_id} | endpoint={req_endpoint} | "
        f"match_id={req_match_id} | match={match_name} | bet_type={bet_type} | model={MODEL_NAME} | "
        f"refresh_forced={refresh_forced} | source_count={news_data.get('source_count', 0)} | "
        f"context_len={len(context_json)}"
    )

    prompt = f"""
Ты — футбольный эксперт-аналитик уровня ТВ-студии перед большим матчем.
Пиши на русском языке. Стиль — уверенный, конкретный, экспертный, без канцелярита и без шаблонных фраз.

ТВОЯ ЗАДАЧА:
Дать глубокий контекстный анализ матча на основе:
1. новостей и выделенных сигналов;
2. травм, дисквалификаций, сомнительных игроков и возможной ротации;
3. наших модельных вероятностей, xG, BTTS, тоталов;
4. букмекерского рынка и value/edge;
5. мотивации, календаря, домашнего/выездного фактора.

ВАЖНО:
- Не делай вид, что знаешь больше, чем есть во входных данных.
- Игнорируй собственную память о составах команд. Используй только входные данные: новости, сигналы, team_news_context, home_absences/away_absences, suspensions, staff_absences и модельно-рыночный контекст.
- Не называй конкретных игроков, если их фамилий нет во входных данных. Если нужно описать силу команды без подтвержденных фамилий, пиши "атакующая группа", "фланговые игроки", "центр поля", но не выдумывай имена.
- Если структурированный список травм/отсутствующих не передан, запрещено писать "травм нет", "потерь нет", "команда в полном составе", "без явных кадровых потерь", "нет травмированных или дисквалифицированных". Не повторяй шаблонную фразу на каждый матч: один раз коротко отметь, что верифицированный список потерь во входных данных отсутствует, и дальше анализируй новости, модель, рынок, календарь, мотивацию и неопределённость.
- КРИТИЧЕСКИ ВАЖНО: отсутствие structured team-news НЕ означает стабильную кадровую ситуацию. Запрещено делать вывод "обе команды в стабильной кадровой ситуации", "ни одна команда не сталкивается с травмами", "можно выставить сильнейшие составы", если это прямо не подтверждено источником.
- Если во входных данных есть home_absences/away_absences/home_suspensions/away_suspensions/staff_absences, они имеют приоритет над общими новостями NewsAPI.
- Если team_news_context.team_news_confidence = "external_unverified", используй эти данные как внешний team-news контекст: называй фамилии и статусы из raw_line, но обязательно оговаривай, что это внешний автоматический источник, а не подтверждённый официальный lineup.
- Никогда не пиши, что у команды "нет потерь", "отсутствуют подтвержденные потери", "кадровых проблем нет" или что это даёт ей преимущество по составу, если team_news_no_absences_confirmed != true. Пустой список по одной команде означает только "внешний слой не нашёл релевантных сигналов", но НЕ подтверждает отсутствие травм/дисквалификаций.
- Если у одной команды есть home_absences/away_absences, а у другой список пустой, формулируй так: "по второй команде внешний слой не нашёл релевантных подтверждений; это не равно отсутствию потерь".
- Дисквалификация или отсутствие главного тренера — это staff/team-management factor, а не injuries_risk. Упоминай это только если такой факт есть во входных данных.
- Для value используй value_1x2, если он передан. Не называй value положительным, если value_1x2.ev <= 0.
- value_1x2.ev — это decimal EV: 0.03 = +3%, 0.10 = +10%, 0.3965 = +39.65%.
- Если value_1x2.ev >= 0.10, это высокий расчётный value, но его всё равно надо дисконтировать качеством данных, новостями, составами и лимитами рынка.
- Не называй EV >= 0.10 слабым или "не слишком сильным"; правильнее: "математически высокий, но требующий проверки входных данных".
- Если факт не подтвержден входными данными, используй формулировку: "по доступным данным".
- Не выдумывай отсутствие тренера, травмы, дисквалификации, мотивацию, текущий состав или бывших игроков.

- Не делай вид, что знаешь больше, чем есть во входных данных.
- Если факт не подтвержден входными данными, используй формулировку: "по доступным данным".
- Не выдумывай отсутствие тренера, травмы, дисквалификации или мотивацию.
- Если в новостях/сигналах есть absences, injuries, unavailable players, doubtful players или suspensions — обязательно разбери это в первых абзацах.
- Запрещено писать "обе команды в стабильной кадровой ситуации", если у одной команды список отсутствующих заметно шире.
- Запрещено писать "нет явных кадровых потерь", если во входных сигналах перечислены отсутствующие игроки.
- Не называй injuries_risk = "low", если у одной команды несколько отсутствующих и среди них есть игроки основы или важной ротации.
- Разделяй отсутствующих по значимости: лидер/основа, важная ротация, глубина состава, молодёжный контур, резервный вратарь.
- Если игроки неизвестны или похожи на молодёжный контур, прямо скажи, что их влияние ограничено.
- Не преувеличивай список травм: много фамилий не всегда означает кадровую катастрофу.

КАК АНАЛИЗИРОВАТЬ:
1. Кадровая ситуация:
   - сравни обе команды;
   - назови конкретные фамилии из входных данных;
   - выдели наиболее значимые потери;
   - объясни, почему остальные потери могут быть менее критичны.
2. Тактика:
   - объясни влияние на фланги, прессинг, билд-ап, глубину состава, стандарты, контроль темпа или оборону.
3. Мотивация:
   - учитывай домашнее поле, статус турнира, решённые задачи в лиге, плотность календаря.
4. Рынок и модель:
   - сопоставь 1X2 вероятности, коэффициенты и edge;
   - используй value_1x2 из МОДЕЛЬНОГО И РЫНОЧНОГО КОНТЕКСТА, если он передан;
   - value считается так: model_prob_decimal * odd - 1;
   - не называй value положительным, если value_1x2.ev <= 0;
   - показывай EV в процентах: ev=0.3965 означает примерно +39.65%;
   - если value_1x2.ev >= 0.10, не называй его слабым; называй его высоким расчётным value с оговоркой о качестве данных;
   - если edge/value меньше 3%, не продавай это как сильный value;
   - если рынок почти равен модели, говори о слабом/пограничном value;
   - если модель спорит с рынком, объясни, почему нужна осторожность.
5. Финальный betting angle:
   - дай практический вывод: value есть / value слабый / лучше пропуск / только live / нужна осторожность.

МАТЧ:
{match_name}

ВАЖНО ПО НАЗВАНИЯМ КОМАНД:
- Используй названия команд из строки матча и контекста.
- FC Bayern München / Bayern Munich по-русски — "Бавария", не "Байер".
- Bayer Leverkusen — это другая команда. Не путай Bayern и Bayer.

ТИП АНАЛИЗА / РЫНОК:
{bet_type}

ВЫДЕЛЕННЫЕ НОВОСТНЫЕ СИГНАЛЫ:
{news_signal_block}

СЫРЫЕ НОВОСТИ:
{news_data['context']}

МЕТАДАННЫЕ НОВОСТЕЙ:
- source_count: {news_data['source_count']}
- news_freshness_hours: {news_data['freshness_hours']}

МОДЕЛЬНЫЙ И РЫНОЧНЫЙ КОНТЕКСТ:
{context_json}

ДОПОЛНИТЕЛЬНАЯ ИНСТРУКЦИЯ ПО КАЧЕСТВУ КОНТЕКСТА:
{low_context_instruction}

ПРАВИЛА ДЛЯ uncertainty_score:
- 0.15-0.30: контекст свежий, составы понятны, рынок и модель не конфликтуют.
- 0.30-0.45: есть несколько факторов неопределенности, но картина читается.
- 0.45-0.65: есть спор модели с рынком, кадровые вопросы, сомнительная мотивация или неполные новости.
- 0.65+: хаос: слабые новости, много неизвестных, сильный конфликт модели/рынка, сомнительные составы.

ПРАВИЛА ДЛЯ injuries_risk:
- "low": нет значимых потерь основы/ротации или потери явно второстепенные.
- "medium": есть несколько отсутствующих, один-два важных игрока основы/ротации, либо список одной команды заметно шире.
- "high": несколько ключевых игроков основы отсутствуют, есть серьёзный дисбаланс состава.
- "unknown": данных недостаточно.

ПРАВИЛА ДЛЯ confidence_score:
- высокий confidence только если вывод хорошо обоснован свежими новостями и модельно-рыночным контекстом;
- если source_count низкий или новости старые, confidence не выше 0.65;
- если в данных есть противоречие, confidence не выше 0.75.

ТРЕБОВАНИЯ К detailed_reason:
- 3-5 содержательных абзацев;
- стиль эксперта на ТВ;
- конкретные фамилии и факторы только если они есть во входных данных;
- без воды;
- запрещены универсальные повторяющиеся вступления вроде "обе команды подходят в относительно стабильной кадровой ситуации";
- если новостей мало, не делай вид, что кадровая ситуация стабильна: объясни, что главный риск — неполнота team-news;
- обязательно свяжи кадровую ситуацию с betting angle;
- последняя фраза должна быть практичной для беттора.

Верни строго JSON без markdown, без ```json и без пояснений вне JSON.

Формат:
{{
  "detailed_reason": "Экспертный анализ на 3-5 абзацев...",
  "injuries_risk": "low",
  "uncertainty_score": 0.35,
  "confidence_score": 0.75,
  "lineup_confirmed": false,
  "source_count": {news_data['source_count']},
  "news_freshness_hours": {news_data['freshness_hours']}
}}
"""


    try:
        raw_output = ai_client.generate_risk_analysis(prompt, model=MODEL_NAME)
        json_match = re.search(r"\{.*\}", raw_output, re.DOTALL)
        if not json_match:
            raise ValueError("JSON не найден в ответе")

        payload = json.loads(json_match.group(0))

        if isinstance(payload, dict):
            # Backward compatibility: если модель вдруг вернула старое поле reason.
            if "detailed_reason" not in payload and payload.get("reason"):
                payload["detailed_reason"] = payload.get("reason")

            # Эти поля обязательны для схемы, но лучше гарантировать их на backend,
            # а не падать из-за неполного JSON от LLM.
            payload.setdefault("source_count", int(news_data.get("source_count", 0) or 0))
            payload.setdefault("news_freshness_hours", int(news_data.get("freshness_hours", 999) or 999))
            payload.setdefault("lineup_confirmed", False)

        parsed_data = LLMResponseSchema.model_validate(payload)
        data = parsed_data.model_dump()
        # Backend override: structured absences are more reliable than LLM label.

        data["source_count"] = news_data["source_count"]
        data["news_freshness_hours"] = news_data["freshness_hours"]
        data["cache_status"] = "fresh"

        data = _normalize_response_fields(data)

        # Backend override: if universal/structured team-news context contains absences,
        # do not allow the LLM to keep injuries_risk as low/unknown.
        try:
            structured_absence_count = 0
            ctx_for_abs = extra_context or {}
            tn_for_abs = ctx_for_abs.get("team_news_context") or {}
            if not isinstance(tn_for_abs, dict):
                tn_for_abs = {}

            for abs_key in [
                "home_absences",
                "away_absences",
                "home_doubtful",
                "away_doubtful",
                "home_suspensions",
                "away_suspensions",
            ]:
                val = tn_for_abs.get(abs_key)
                if val is None:
                    val = ctx_for_abs.get(abs_key)
                if isinstance(val, list):
                    structured_absence_count += len(val)

            if structured_absence_count >= 1:
                if data.get("injuries_risk") in {"low", "unknown", None, ""}:
                    data["injuries_risk"] = "medium"
                data["uncertainty_score"] = max(float(data.get("uncertainty_score", 0.5) or 0.5), 0.40)

            if structured_absence_count >= 5:
                data["uncertainty_score"] = max(float(data.get("uncertainty_score", 0.5) or 0.5), 0.48)
        except Exception:
            pass

        # Backend override: if extracted news signals contain injuries/suspensions,
        # do not allow the LLM to label squad risk as low/unknown.
        try:
            signal_absence_count = 0
            for block_key in ["team_1", "team_2", "general"]:
                block = (news_signals or {}).get(block_key, {}) or {}
                signal_absence_count += len(block.get("injuries", []) or [])
                signal_absence_count += len(block.get("suspensions", []) or [])

            if signal_absence_count >= 1:
                if data.get("injuries_risk") in {"low", "unknown", None, ""}:
                    data["injuries_risk"] = "medium"
                data["uncertainty_score"] = max(float(data.get("uncertainty_score", 0.5) or 0.5), 0.38)

            if signal_absence_count >= 5:
                data["uncertainty_score"] = max(float(data.get("uncertainty_score", 0.5) or 0.5), 0.45)
        except Exception:
            pass

        data["detailed_reason"] = _sanitize_reason_text(
            text=data.get("detailed_reason", ""),
            match_name=match_name,
            news_data=news_data,
        )
        data["detailed_reason"] = _guard_unconfirmed_absence_claims(
            data.get("detailed_reason", ""),
            extra_context=locals().get("extra_context"),
        )

        cache_payload = {
            "injuries_risk": data["injuries_risk"],
            "uncertainty_score": data["uncertainty_score"],
            "detailed_reason": data["detailed_reason"],
            "source_count": data["source_count"],
            "confidence_score": data["confidence_score"],
            "lineup_confirmed": data["lineup_confirmed"],
            "news_freshness_hours": data["news_freshness_hours"],
        }

        with SessionLocal() as db:
            try:
                existing = db.query(LLMCache).filter(LLMCache.cache_key == cache_key).first()
                if existing:
                    existing.match_name = match_name
                    existing.bet_type = bet_type
                    existing.response_data = cache_payload
                    existing.created_at = datetime.now(timezone.utc)
                else:
                    new_cache = LLMCache(
                        cache_key=cache_key,
                        match_name=match_name,
                        bet_type=bet_type,
                        response_data=cache_payload,
                    )
                    db.add(new_cache)
                db.commit()
            except IntegrityError:
                db.rollback()

        return data

    except Exception as e:
        logger.error(f"❌ Ошибка LLM: {e}")
        return _get_fallback_response(f"Ошибка AI: {str(e)[:120]}", cache_status="error")



# FORCED_TEAM_NEWS_MANDATORY_SUMMARY_WRAPPER_INSTALLED
def _qb_team_news_item_name_list(items, limit: int = 16) -> str:
    if not isinstance(items, list) or not items:
        return "внешний слой не нашёл релевантных сигналов"

    result = []

    for item in items[:limit]:
        if not isinstance(item, dict):
            continue

        name = str(item.get("name") or "").strip()
        if not name:
            continue

        status = str(item.get("status") or "").strip()
        source = str(item.get("source") or "").strip()
        confidence = str(item.get("confidence") or "").strip()

        meta = []
        if status:
            meta.append(status)
        if source:
            meta.append(source)
        if confidence:
            meta.append(confidence)

        if meta:
            result.append(f"{name} ({', '.join(meta)})")
        else:
            result.append(name)

    return "; ".join(result) if result else "внешний слой не нашёл релевантных сигналов"


def _qb_build_critical_team_news_mandatory_summary(match_name: str, extra_context: dict | None) -> str:
    if not isinstance(extra_context, dict):
        extra_context = {}

    team_news = (
        extra_context.get("team_news_context")
        or extra_context.get("team_news")
        or extra_context.get("injuries")
        or {}
    )

    # Если merge по какой-то причине не положил provider-data в extra_context,
    # берём напрямую из provider.
    if not isinstance(team_news, dict) or not team_news.get("team_news_found"):
        try:
            provider_data = get_universal_match_team_news(match_name)
            if isinstance(provider_data, dict):
                team_news = provider_data
        except Exception:
            team_news = {}

    if not isinstance(team_news, dict):
        team_news = {}

    home_team = str(
        team_news.get("home_team")
        or extra_context.get("home_team")
        or "Home team"
    )

    away_team = str(
        team_news.get("away_team")
        or extra_context.get("away_team")
        or "Away team"
    )

    home_absences = team_news.get("home_absences") or []
    away_absences = team_news.get("away_absences") or []
    home_doubtful = team_news.get("home_doubtful") or []
    away_doubtful = team_news.get("away_doubtful") or []
    home_suspensions = team_news.get("home_suspensions") or []
    away_suspensions = team_news.get("away_suspensions") or []

    total = (
        len(home_absences)
        + len(away_absences)
        + len(home_doubtful)
        + len(away_doubtful)
        + len(home_suspensions)
        + len(away_suspensions)
    )

    if total <= 0:
        return (
            "КРИТИЧЕСКИЙ TEAM-NEWS БЛОК: внешний слой не нашёл релевантных "
            "сигналов по травмам, сомнительным игрокам или дисквалификациям. "
            "Это НЕ означает, что потерь нет. Запрещено писать, что у команд "
            "нет потерь, нет травм, нет дисквалификаций или что кадровая ситуация стабильна."
        )

    return "\n".join([
        "КРИТИЧЕСКИЙ TEAM-NEWS БЛОК: обязательно используй эти данные в анализе.",
        f"Матч: {match_name}.",
        f"{home_team} — травмы/потери: {_qb_team_news_item_name_list(home_absences)}.",
        f"{home_team} — сомнительные: {_qb_team_news_item_name_list(home_doubtful)}.",
        f"{home_team} — дисквалификации: {_qb_team_news_item_name_list(home_suspensions)}.",
        f"{away_team} — травмы/потери: {_qb_team_news_item_name_list(away_absences)}.",
        f"{away_team} — сомнительные: {_qb_team_news_item_name_list(away_doubtful)}.",
        f"{away_team} — дисквалификации: {_qb_team_news_item_name_list(away_suspensions)}.",
        (
            "Если по категории написано 'внешний слой не нашёл релевантных сигналов', "
            "это означает только отсутствие найденного сигнала, а НЕ подтверждение отсутствия потерь."
        ),
        (
            "Запрещённые выводы без явного team_news_no_absences_confirmed=true: "
            "'нет подтверждённых потерь', 'нет явных травм', 'кадровых проблем нет', "
            "'команда имеет преимущество по составу из-за отсутствия потерь'."
        ),
        (
            "Если source=manual_team_news_override или confidence=manual_curated_unverified, "
            "формулируй как 'по внешнему/ручному team-news контексту', но всё равно перечисляй игроков."
        ),
    ])


def _qb_force_team_news_mandatory_summary(match_name: str, extra_context: dict | None) -> dict:
    if not isinstance(extra_context, dict):
        extra_context = {}

    team_news = (
        extra_context.get("team_news_context")
        or extra_context.get("team_news")
        or extra_context.get("injuries")
        or {}
    )

    if not isinstance(team_news, dict) or not team_news.get("team_news_found"):
        try:
            provider_data = get_universal_match_team_news(match_name)
            if isinstance(provider_data, dict):
                team_news = provider_data
                extra_context["team_news_context"] = provider_data
        except Exception:
            pass

    summary = _qb_build_critical_team_news_mandatory_summary(match_name, extra_context)

    extra_context["CRITICAL_TEAM_NEWS_MANDATORY_SUMMARY"] = summary
    extra_context["team_news_mandatory_summary"] = summary
    extra_context["team_news_no_absences_confirmed"] = False

    if isinstance(team_news, dict):
        team_news["llm_mandatory_summary"] = summary
        team_news["team_news_no_absences_confirmed"] = False
        extra_context["team_news_context"] = team_news

    # Дополнительный текстовый якорь для prompt/json context.
    existing_notes = extra_context.get("important_context_notes")
    if isinstance(existing_notes, list):
        existing_notes.append(summary)
    else:
        extra_context["important_context_notes"] = [summary]

    return extra_context


# Wrap existing merge function so even direct calls to _merge_universal_team_news_context()
# return mandatory summary.
try:
    _qb_original_merge_universal_team_news_context = _merge_universal_team_news_context

    def _merge_universal_team_news_context(match_name: str, extra_context: dict | None) -> dict:
        merged = _qb_original_merge_universal_team_news_context(match_name, extra_context)
        return _qb_force_team_news_mandatory_summary(match_name, merged)

except Exception:
    pass



# AI_ANALYST_ENSURE_TEAM_NEWS_PROVIDER_IMPORT_INSTALLED
try:
    get_universal_match_team_news
except NameError:
    try:
        from src.integrations.team_news_provider import get_universal_match_team_news
    except Exception:
        pass
