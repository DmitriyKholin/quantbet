import os
import time
import requests
from datetime import datetime, timedelta, timezone
from collections import defaultdict
from thefuzz import process
from src.config import settings
from src.db.database import SessionLocal
from src.db.models import Match, Team, TeamAlias, OddsSnapshot, League
from src.utils.logger import logger
from src.integrations.api_clients import get_retry_session
from src.services.odds_budget_service import check_budget, record_response, mark_remote_quota_exhausted

LEAGUES_MAPPING = {
    "soccer_epl": "PL",
    "soccer_spain_la_liga": "PD",
    "soccer_italy_serie_a": "SA",
    "soccer_germany_bundesliga": "BL1",
    "soccer_france_ligue_one": "FL1",
    "soccer_uefa_champs_league": "CL",
    "soccer_efl_champ": "ELC",
    "soccer_netherlands_eredivisie": "DED",
    "soccer_brazil_campeonato": "BSA",
    "soccer_portugal_primeira_liga": "PPL",
    "soccer_fifa_world_cup": "WC",
    "soccer_uefa_european_championship": "EC",
}

# Кубковые турниры — команды принадлежат разным лигам
CUP_COMPETITIONS = {"CL", "WC", "EC"}

ODDS_API_QUOTA_EXHAUSTED = False


class OddsAPIQuotaExhausted(Exception):
    pass


def _odds_bool_env(name: str, default: bool = True) -> bool:
    value = str(os.getenv(name, str(default))).strip().lower()
    return value in {"1", "true", "yes", "on"}


def _enabled_markets() -> list[str]:
    raw = str(os.getenv("ODDS_MARKETS", "h2h")).strip()
    markets = [m.strip() for m in raw.split(",") if m.strip()]
    allowed = {"h2h", "totals"}
    result = [m for m in markets if m in allowed]
    return result or ["h2h"]


ODDS_API_QUOTA_EXHAUSTED = False


def is_odds_fetch_enabled() -> bool:
    return str(os.getenv("ODDS_FETCH_ENABLED", "true")).lower() in {"1", "true", "yes", "on"}


class OddsAPIQuotaExhausted(Exception):
    pass



def get_safe_team_match(db, bookie_name: str, db_team_names: list, league_code: str = ""):
    """
    Сопоставляет имя команды из букмекерского API с именем в БД.
    Для кубковых турниров ищет по всем командам в БД, а не только внутри лиги.
    """
    # 1. Точное совпадение по алиасу
    alias = db.query(TeamAlias).filter(
        TeamAlias.alias == bookie_name,
        TeamAlias.source == "odds_api"
    ).first()
    if alias and alias.team.name in db_team_names:
        return alias.team.name

    # 2. Точное совпадение по имени
    if bookie_name in db_team_names:
        return bookie_name

    # 3. Fuzzy match
    fuzzy_result = process.extractOne(bookie_name, db_team_names)
    if not fuzzy_result:
        return None
    match, score = fuzzy_result

    if score >= 85:
        return match
    return None


def _normalize_name(value: str) -> str:
    return str(value or "").strip().lower()


def _request_market_data(session, sport_key: str, market_key: str) -> list:
    global ODDS_API_QUOTA_EXHAUSTED

    if ODDS_API_QUOTA_EXHAUSTED:
        logger.warning(
            f"⛔ Odds API quota exhausted in process. Skip request | "
            f"sport_key={sport_key} | market={market_key}"
        )
        return []

    allowed, reason, snap = check_budget(estimated_cost=1)
    if not allowed:
        logger.warning(
            f"⏸️ Odds API budget guard: request skipped | reason={reason} | "
            f"sport_key={sport_key} | market={market_key} | "
            f"daily={snap.get('daily_spent')}/{snap.get('daily_budget')} | "
            f"monthly={snap.get('effective_monthly_spent')}/{snap.get('monthly_budget')} | "
            f"remote_remaining={snap.get('remote_remaining')}"
        )
        return []

    url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds"
    params = {
        "apiKey": settings.ODDS_API_KEY,
        "regions": "eu",
        "markets": market_key,
        "oddsFormat": "decimal",
    }

    response = session.get(url, params=params, timeout=20)

    body = str(response.text or "")[:500]

    if response.status_code in (401, 403):
        if "OUT_OF_USAGE_CREDITS" in body or "Usage quota has been reached" in body:
            ODDS_API_QUOTA_EXHAUSTED = True
            snap = mark_remote_quota_exhausted(response.headers)
            logger.error(
                f"⛔ Odds API quota exhausted | status={response.status_code} | "
                f"sport_key={sport_key} | market={market_key} | "
                f"remote_used={snap.get('remote_used')} | "
                f"remote_remaining={snap.get('remote_remaining')} | body={body}"
            )
            raise OddsAPIQuotaExhausted("Odds API usage quota exhausted")

        logger.error(
            f"❌ Odds API auth/access error | status={response.status_code} | "
            f"sport_key={sport_key} | market={market_key} | body={body}"
        )
        raise RuntimeError(f"Odds API auth/access error status={response.status_code}")

    if response.status_code == 429:
        logger.warning(
            f"⚠️ Odds API rate limit | status=429 | "
            f"sport_key={sport_key} | market={market_key} | body={body}"
        )
        raise RuntimeError("Odds API rate limit")

    try:
        response.raise_for_status()
    except requests.exceptions.HTTPError as e:
        logger.warning(
            f"⚠️ Odds API HTTP error | status={response.status_code} | "
            f"sport_key={sport_key} | market={market_key} | body={body}"
        )
        raise RuntimeError(f"Odds API HTTP error status={response.status_code}") from e

    snap = record_response(response.headers, estimated_cost=1)
    logger.info(
        f"📉 Odds API usage | sport_key={sport_key} | market={market_key} | "
        f"daily={snap.get('daily_spent')}/{snap.get('daily_budget')} | "
        f"monthly={snap.get('effective_monthly_spent')}/{snap.get('monthly_budget')} | "
        f"remote_used={snap.get('remote_used')} | "
        f"remote_remaining={snap.get('remote_remaining')}"
    )

    data = response.json()
    return data if isinstance(data, list) else []

def _extract_h2h_odds(bookmaker: dict, home_team_api: str, away_team_api: str) -> dict | None:
    markets = bookmaker.get("markets") or []
    h2h_market = next((m for m in markets if m.get("key") == "h2h"), None)
    if not h2h_market:
        return None
    outcomes = h2h_market.get("outcomes") or []
    odd_home_val = next((o.get("price") for o in outcomes if o.get("name") == home_team_api), None)
    odd_away_val = next((o.get("price") for o in outcomes if o.get("name") == away_team_api), None)
    odd_draw_val = next((o.get("price") for o in outcomes if _normalize_name(o.get("name")) == "draw"), None)
    if odd_home_val and odd_away_val:
        return {
            "home_win": float(odd_home_val),
            "draw": float(odd_draw_val) if odd_draw_val else 0.0,
            "away_win": float(odd_away_val),
        }
    return None


def _extract_totals_odds(bookmaker: dict, target_point: float = 2.5) -> dict:
    markets = bookmaker.get("markets") or []
    totals_market = next((m for m in markets if m.get("key") == "totals"), None)
    if not totals_market:
        return {}
    outcomes = totals_market.get("outcomes") or []
    result = {}
    for outcome in outcomes:
        point = outcome.get("point")
        price = outcome.get("price")
        name = _normalize_name(outcome.get("name"))
        if point is None or price is None:
            continue
        try:
            point_value = float(point)
        except Exception:
            continue
        if abs(point_value - target_point) > 1e-9:
            continue
        if name == "over":
            result["total_over_2_5"] = float(price)
        elif name == "under":
            result["total_under_2_5"] = float(price)
    return result


def _merge_events_by_id(*datasets: list[list[dict]]) -> list[dict]:
    merged = defaultdict(lambda: {
        "id": None,
        "sport_key": None,
        "commence_time": None,
        "home_team": None,
        "away_team": None,
        "bookmakers_map": {}
    })
    for dataset in datasets:
        for event in dataset or []:
            event_id = event.get("id")
            if not event_id:
                continue
            row = merged[event_id]
            row["id"] = event_id
            row["sport_key"] = event.get("sport_key")
            row["commence_time"] = event.get("commence_time")
            row["home_team"] = event.get("home_team")
            row["away_team"] = event.get("away_team")
            for bookmaker in event.get("bookmakers", []):
                title = bookmaker.get("title")
                if not title:
                    continue
                if title not in row["bookmakers_map"]:
                    row["bookmakers_map"][title] = {
                        "title": title,
                        "markets": []
                    }
                row["bookmakers_map"][title]["markets"].extend(bookmaker.get("markets", []))
    result = []
    for _, row in merged.items():
        result.append({
            "id": row["id"],
            "sport_key": row["sport_key"],
            "commence_time": row["commence_time"],
            "home_team": row["home_team"],
            "away_team": row["away_team"],
            "bookmakers": list(row["bookmakers_map"].values())
        })
    return result


def fetch_odds_for_league(sport_key: str, db_league_code: str, force_snapshot: bool = False):
    global ODDS_API_QUOTA_EXHAUSTED

    if not is_odds_fetch_enabled():
        logger.warning(
            f"⏸️ Odds fetch отключен через ODDS_FETCH_ENABLED=false | "
            f"sport_key={sport_key} | league={db_league_code}"
        )
        return

    if ODDS_API_QUOTA_EXHAUSTED:
        logger.warning(
            f"⛔ Odds API quota exhausted. Пропускаем запрос | "
            f"sport_key={sport_key} | league={db_league_code}"
        )
        return

    logger.info(f"💰 Запрашиваем коэффициенты для {sport_key} ({db_league_code})...")
    session = get_retry_session(retries=3, backoff_factor=2)
    is_cup = db_league_code in CUP_COMPETITIONS

    enabled_markets = _enabled_markets()
    logger.info(f"🎛️ Enabled odds markets for {sport_key}: {enabled_markets}")

    h2h_data = []
    totals_data = []

    if "h2h" in enabled_markets:
        try:
            h2h_data = _request_market_data(session, sport_key, "h2h")
        except Exception as e:
            logger.warning(f"⚠️ Ошибка API ({sport_key}, h2h): {e}")
            return
    else:
        logger.warning(f"⏸️ h2h market disabled for {sport_key}")
        return

    if "totals" in enabled_markets:
        try:
            totals_data = _request_market_data(session, sport_key, "totals")
        except Exception as e:
            logger.warning(f"⚠️ Ошибка API ({sport_key}, totals): {e}")
            totals_data = []
    else:
        logger.info(f"⏸️ totals market disabled for {sport_key} by ODDS_MARKETS")

    # ВАЖНО ДЛЯ FREE API:
    # Рынок spreads сейчас не используется в логике value/settlement.
    # Не запрашиваем его, чтобы не тратить quota.
    data = _merge_events_by_id(h2h_data, totals_data)
    if not data:
        logger.info(f"ℹ️ Пустой ответ по коэффициентам для {sport_key}")
        return

    with SessionLocal() as db:
        league_db = db.query(League).filter(League.code == db_league_code).first()
        if not league_db:
            return

        # Для кубковых турниров берём ВСЕ команды из БД
        if is_cup:
            league_teams = db.query(Team).all()
        else:
            league_teams = db.query(Team).filter(Team.league_id == league_db.id).all()

        team_names = [t.name for t in league_teams]
        saved_count = 0

        for event in data:
            commence_time_str = event.get("commence_time")
            if not commence_time_str:
                continue
            kickoff_api = datetime.strptime(
                commence_time_str,
                "%Y-%m-%dT%H:%M:%SZ"
            ).replace(tzinfo=timezone.utc)

            home_team_api = event.get("home_team")
            away_team_api = event.get("away_team")
            if not home_team_api or not away_team_api:
                continue

            match_home = get_safe_team_match(db, home_team_api, team_names, db_league_code)
            match_away = get_safe_team_match(db, away_team_api, team_names, db_league_code)

            if not match_home:
                logger.warning(f"Unmatched home team: {home_team_api}")
                continue
            if not match_away:
                logger.warning(f"Unmatched away team: {away_team_api}")
                continue

            ht_obj = next((t for t in league_teams if t.name == match_home), None)
            at_obj = next((t for t in league_teams if t.name == match_away), None)
            if not ht_obj or not at_obj:
                continue

            match_candidates = db.query(Match).filter(
                Match.league_id == league_db.id,
                Match.home_team_id == ht_obj.id,
                Match.away_team_id == at_obj.id,
                Match.date >= (kickoff_api - timedelta(hours=24)),
                Match.date <= (kickoff_api + timedelta(hours=24))
            ).all()

            if not match_candidates:
                logger.warning(
                    f"No match candidate in DB: {match_home} vs {match_away} | kickoff={kickoff_api} | league={db_league_code}"
                )
                continue

            match_db = min(
                match_candidates,
                key=lambda m: abs((m.date - kickoff_api).total_seconds())
            )

            for bookie in event.get("bookmakers", []):
                h2h_odds = _extract_h2h_odds(bookie, home_team_api, away_team_api)
                totals_odds = _extract_totals_odds(bookie, target_point=2.5)

                if not h2h_odds:
                    continue
                odds_dict = {
                    **h2h_odds,
                    **totals_odds,
                }
                if not odds_dict:
                    continue

                last_snap = db.query(OddsSnapshot).filter(
                    OddsSnapshot.match_id == match_db.id,
                    OddsSnapshot.bookmaker == bookie["title"]
                ).order_by(OddsSnapshot.created_at.desc()).first()

                if last_snap and last_snap.odds_data == odds_dict and not force_snapshot:
                    # ВАЖНО ДЛЯ CLV:
                    # Если API вернул те же коэффициенты, старый код не сохранял новый snapshot.
                    # Из-за этого в БД могла отсутствовать свежая линия около kickoff,
                    # хотя запрос к API реально был сделан.
                    #
                    # Поэтому одинаковые odds тоже сохраняем, если последний идентичный
                    # snapshot старше ODDS_IDENTICAL_REFRESH_HOURS.
                    try:
                        min_identical_refresh_hours = float(os.getenv("ODDS_IDENTICAL_REFRESH_HOURS", "6"))
                    except Exception:
                        min_identical_refresh_hours = 6.0

                    try:
                        last_created_at = last_snap.created_at
                        if last_created_at.tzinfo is None:
                            last_created_at = last_created_at.replace(tzinfo=timezone.utc)
                        identical_age_hours = (
                            datetime.now(timezone.utc) - last_created_at
                        ).total_seconds() / 3600.0
                    except Exception:
                        identical_age_hours = 0.0

                    if identical_age_hours < min_identical_refresh_hours:
                        continue

                db.add(OddsSnapshot(
                    match_id=match_db.id,
                    bookmaker=bookie["title"],
                    odds_data=odds_dict,
                    created_at=datetime.now(timezone.utc),
                    is_mock=False
                ))
                saved_count += 1

        db.commit()
        if saved_count > 0:
            logger.info(f"🎉 Сохранено новых кэфов: {saved_count} для {db_league_code}")
        else:
            logger.info(f"ℹ️ Новых снимков коэффициентов для {db_league_code} не найдено")


if __name__ == "__main__":
    for sport_key, db_code in LEAGUES_MAPPING.items():
        fetch_odds_for_league(sport_key, db_code)
        time.sleep(2)
