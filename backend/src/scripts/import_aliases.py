import os
import json
from src.db.database import SessionLocal
from src.db.models import Team, TeamAlias
from src.utils.logger import logger

MAPPING_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ingestion", "team_mapping.json")

def import_aliases():
    logger.info("🔄 Перенос алиасов команд из JSON в Базу Данных...")
    if not os.path.exists(MAPPING_FILE):
        logger.error(f"Файл {MAPPING_FILE} не найден.")
        return

    with open(MAPPING_FILE, "r", encoding="utf-8") as f:
        mapping = json.load(f)

    added = 0
    with SessionLocal() as db:
        for bookie_name, db_name in mapping.items():
            team = db.query(Team).filter(Team.name == db_name).first()
            if not team:
                logger.warning(f"⚠️ Команда '{db_name}' не найдена в БД. Пропускаем '{bookie_name}'.")
                continue

                # ИСПРАВЛЕНИЕ: Ищем по связке (alias, source)
            existing_alias = db.query(TeamAlias).filter(
                TeamAlias.alias == bookie_name,
                TeamAlias.source == "odds_api"
            ).first()

            if not existing_alias:
                new_alias = TeamAlias(team_id=team.id, alias=bookie_name, source="odds_api")
                db.add(new_alias)
                added += 1
        db.commit()

    logger.info(f"✅ Успешно добавлено {added} новых алиасов в БД. Файл JSON больше не нужен!")

if __name__ == "__main__":
    import_aliases()