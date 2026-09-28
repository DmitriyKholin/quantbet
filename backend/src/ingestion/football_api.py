import time
import requests
from src.config import settings
from src.db.database import SessionLocal
from src.db.models import League, Team
from src.utils.logger import logger
BASE_URL = "https://api.football-data.org/v4"
HEADERS = {"X-Auth-Token": settings.FOOTBALL_DATA_API_KEY}
# Все доступные бесплатные турниры
COMPETITIONS = [
    "WC", "CL", "BL1", "DED", "BSA", "PD", "FL1",
    "ELC", "PPL", "EC", "SA", "PL"
]
def sync_league_and_teams(league_code: str):
    logger.info(f"🔄 Синхронизация лиги: {league_code}...")
    url = f"{BASE_URL}/competitions/{league_code}/teams"
    response = requests.get(url, headers=HEADERS)
    # Защита от лимитов (HTTP 429 Too Many Requests)
    if response.status_code == 429:
        logger.warning(f"⚠️ Достигнут лимит API! Ждем 60 секунд...")
        time.sleep(60)
        response = requests.get(url, headers=HEADERS)
    if response.status_code != 200:
        logger.error(f"❌ Ошибка API для {league_code}: {response.status_code} - {response.text}")
        return
    data = response.json()
    # Безопасное извлечение данных (избегаем KeyError)
    competition_data = data.get("competition", {})
    teams_data = data.get("teams", [])
    league_name = competition_data.get("name", f"Unknown League {league_code}")
    area_data = competition_data.get("area", {})
    country_name = area_data.get("name", "Unknown")
    # Открываем сессию к БД
    with SessionLocal() as db:
        # 1. Сохраняем или обновляем Лигу
        league = db.query(League).filter(League.code == league_code).first()
        if not league:
            league = League(
                name=league_name,
                country=country_name,
                code=league_code
            )
            db.add(league)
            db.commit()
            db.refresh(league)
            logger.info(f"✅ Добавлена лига: {league.name} ({country_name})")
        else:
            logger.debug(f"⚡ Лига {league.name} уже в базе.")
            # 2. Сохраняем Команды
        added_teams = 0
        for t_data in teams_data:
            team_name = t_data.get("name")
            if not team_name:
                continue
                # ИСПРАВЛЕНИЕ P0: Проверяем по (league_id, name)
            existing_team = db.query(Team).filter(
                Team.name == team_name,
                Team.league_id == league.id
            ).first()
            if not existing_team:
                new_team = Team(name=team_name, league_id=league.id)
                db.add(new_team)
                added_teams += 1
        db.commit()
        logger.info(f"✅ Команд добавлено: {added_teams} из {len(teams_data)}.")
if __name__ == "__main__":
    if not settings.FOOTBALL_DATA_API_KEY:
        logger.error("❌ Ошибка: В файле .env не указан FOOTBALL_DATA_API_KEY!")
    else:
        logger.info(f"🚀 Запуск массовой загрузки ({len(COMPETITIONS)} турниров)...")
        for i, code in enumerate(COMPETITIONS):
            sync_league_and_teams(code)
            # Если это не последний турнир, делаем паузу
            if i < len(COMPETITIONS) - 1:
                logger.info("⏳ Ждем 7 секунд для соблюдения лимитов API (10 запросов в минуту)...")
                time.sleep(7)
        logger.info("🎉 Все лиги и команды успешно загружены в базу!")
