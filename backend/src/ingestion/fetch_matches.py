import time
from datetime import datetime, timezone, timedelta
from src.config import settings
from src.db.database import SessionLocal
from src.db.models import League, Team, Match, TeamAlias
from src.services.bet_decision_service import settle_finished_bets
from src.utils.logger import logger
from src.integrations.api_clients import get_retry_session
from src.analysis.ml_model import cache_ml_predictions

BASE_URL = "https://api.football-data.org/v4"
HEADERS = {"X-Auth-Token": settings.FOOTBALL_DATA_API_KEY}

# Все доступные лиги на бесплатном тарифе Football-Data.org
TARGET_LEAGUES = [
    "PL",   # Premier League (Англия)
    "PD",   # La Liga (Испания)
    "SA",   # Serie A (Италия)
    "BL1",  # Bundesliga (Германия)
    "FL1",  # Ligue 1 (Франция)
    "CL",   # UEFA Champions League
    "ELC",  # Championship (Англия, 2-й дивизион)
    "DED",  # Eredivisie (Нидерланды)
    "BSA",  # Brasileirão Série A (Бразилия)
    "PPL",  # Primeira Liga (Португалия)
    "WC",   # FIFA World Cup
    "EC",   # UEFA European Championship
]

# Кубковые турниры — команды принадлежат разным лигам
CUP_COMPETITIONS = {"CL", "WC", "EC"}

SOURCE_NAME = "football-data.org"


def _resolve_team(db, team_name: str, league_id: int, is_cup: bool):
    """
    Находит команду в БД.
    Для кубковых турниров ищет по всем лигам + по алиасам.
    Для обычных лиг ищет строго внутри лиги.
    """
    if is_cup:
        # Сначала точное совпадение по имени (любая лига)
        team = db.query(Team).filter(Team.name == team_name).first()
        if team:
            return team

        # Поиск по алиасам
        alias = db.query(TeamAlias).filter(TeamAlias.alias == team_name).first()
        if alias:
            return db.query(Team).filter(Team.id == alias.team_id).first()

        return None
    else:
        # Для обычных лиг — строго по лиге
        team = db.query(Team).filter(
            Team.name == team_name,
            Team.league_id == league_id
        ).first()
        if team:
            return team

        # Фолбэк на алиасы внутри лиги
        alias = db.query(TeamAlias).filter(TeamAlias.alias == team_name).first()
        if alias:
            t = db.query(Team).filter(
                Team.id == alias.team_id,
                Team.league_id == league_id
            ).first()
            if t:
                return t

        return None


def fetch_matches_for_league(league_code: str):
    logger.info(f"⚽ Скачиваем матчи для: {league_code}...")
    session = get_retry_session(retries=3, backoff_factor=2)
    is_cup = league_code in CUP_COMPETITIONS

    with SessionLocal() as db:
        league_db = db.query(League).filter(League.code == league_code).first()
        if not league_db:
            logger.warning(f"⚠️ Лига {league_code} не найдена в базе. Пропускаем.")
            return

        now = datetime.now(timezone.utc)
        date_from = now.date().isoformat()
        date_to = (now.date() + timedelta(days=30)).isoformat()

        url = f"{BASE_URL}/competitions/{league_code}/matches"
        params = {
            "dateFrom": date_from,
            "dateTo": date_to,
        }

        try:
            response = session.get(url, headers=HEADERS, params=params, timeout=15)
            response.raise_for_status()
        except Exception as e:
            logger.error(
                f"❌ Ошибка API для лиги {league_code} "
                f"(dateFrom={date_from}, dateTo={date_to}): {e}"
            )
            return

        matches_data = response.json().get("matches", [])
        logger.info(
            f"📥 Получено {len(matches_data)} матчей из API "
            f"для {league_code} за период {date_from}..{date_to}."
        )

        processed_count, new_count, skipped_count = 0, 0, 0

        for m in matches_data:
            external_id = str(m["id"])
            utc_date_str = m["utcDate"]
            match_date = datetime.strptime(
                utc_date_str,
                "%Y-%m-%dT%H:%M:%SZ"
            ).replace(tzinfo=timezone.utc)
            status = m["status"]

            home_team_name = m["homeTeam"]["name"]
            away_team_name = m["awayTeam"]["name"]

            # Пропускаем матчи с TBD (жеребьёвка ещё не прошла)
            if not home_team_name or not away_team_name:
                continue
            if home_team_name in ("TBD", "TBA") or away_team_name in ("TBD", "TBA"):
                continue

            home_team = _resolve_team(db, home_team_name, league_db.id, is_cup)
            away_team = _resolve_team(db, away_team_name, league_db.id, is_cup)

            if not home_team or not away_team:
                if home_team is None:
                    logger.debug(
                        f"⚠️ [{league_code}] Команда не найдена в БД: {home_team_name}"
                    )
                if away_team is None:
                    logger.debug(
                        f"⚠️ [{league_code}] Команда не найдена в БД: {away_team_name}"
                    )
                skipped_count += 1
                continue

            score_home = m["score"]["fullTime"].get("home")
            score_away = m["score"]["fullTime"].get("away")

            existing_match = db.query(Match).filter(
                Match.source == SOURCE_NAME,
                Match.external_match_id == external_id
            ).first()

            if existing_match:
                if (
                    existing_match.status != status
                    or existing_match.home_score != score_home
                    or existing_match.away_score != score_away
                    or existing_match.date != match_date
                ):
                    existing_match.status = status
                    existing_match.home_score = score_home
                    existing_match.away_score = score_away
                    existing_match.date = match_date
                    processed_count += 1
            else:
                new_match = Match(
                    source=SOURCE_NAME,
                    external_match_id=external_id,
                    league_id=league_db.id,
                    date=match_date,
                    home_team_id=home_team.id,
                    away_team_id=away_team.id,
                    home_score=score_home,
                    away_score=score_away,
                    status=status
                )
                db.add(new_match)
                new_count += 1

        db.commit()
        logger.info(
            f"✅ Готово: {new_count} новых, {processed_count} обновлено"
            f"{f', {skipped_count} пропущено (команды не найдены)' if skipped_count else ''}."
        )

        settled = settle_finished_bets(db)
        if settled > 0:
            logger.info(f"💰 Рассчитано сыгравших ставок (Settlement + PnL): {settled}")


if __name__ == "__main__":
    logger.info("🚀 Старт загрузки матчей...")
    for code in TARGET_LEAGUES:
        fetch_matches_for_league(code)
        time.sleep(7)

    logger.info("🧠 Обновляем кэш ML-прогнозов...")
    cache_ml_predictions()
