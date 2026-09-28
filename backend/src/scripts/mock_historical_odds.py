import random
from datetime import timedelta
from src.db.database import SessionLocal
from src.db.models import Match, OddsSnapshot
from src.utils.logger import logger

def generate_mock_odds():
    logger.info("🧪 Запуск генерации 'слепых' исторических кэфов (без подглядывания в счет!)...")
    with SessionLocal() as db:
        db.query(OddsSnapshot).filter(OddsSnapshot.is_mock == True).delete()
        db.query(OddsSnapshot).filter(OddsSnapshot.bookmaker == "Pinnacle (Mocked Historical)").delete()
        db.commit()

        finished_matches = db.query(Match).filter(Match.status == "FINISHED").all()
        count = 0
        for m in finished_matches:
            existing = db.query(OddsSnapshot).filter(OddsSnapshot.match_id == m.id).first()
            if existing:
                continue

            base_prob_h, base_prob_x, base_prob_a = 0.44, 0.28, 0.28
            noise_h = random.uniform(-0.07, 0.07)
            noise_a = random.uniform(-0.07, 0.07)

            p_h = max(0.1, base_prob_h + noise_h)
            p_a = max(0.1, base_prob_a + noise_a)
            p_x = max(0.1, 1.0 - p_h - p_a)

            total = p_h + p_x + p_a
            p_h, p_x, p_a = p_h/total, p_x/total, p_a/total

            margin = 1.05
            odd_1 = round(1 / (p_h * margin), 2)
            odd_x = round(1 / (p_x * margin), 2)
            odd_2 = round(1 / (p_a * margin), 2)

            odds_data = {
                "home_win": odd_1,
                "draw": odd_x,
                "away_win": odd_2
            }

            snap = OddsSnapshot(
                match_id=m.id,
                bookmaker="Pinnacle (Mocked Historical)",
                odds_data=odds_data,
                created_at=m.date - timedelta(hours=12),
                is_mock=True
            )
            db.add(snap)
            count += 1

        db.commit()
        logger.info(f"✅ Успешно перегенерировано {count} честных мок-кэфов!")

if __name__ == "__main__":
    generate_mock_odds()