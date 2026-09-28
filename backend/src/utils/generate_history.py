import sys
import os
import random
from datetime import datetime, timedelta

from src.db.database import SessionLocal
from src.db.models import Match, OddsSnapshot

def generate_fake_odds():
    """Генерирует реалистичные коэффициенты"""
    h = round(random.uniform(1.5, 4.0), 2)
    d = round(random.uniform(3.0, 4.0), 2)
    a = round(random.uniform(1.8, 5.0), 2)
    return {"home_win": h, "draw": d, "away_win": a}

def fill_historical_odds():
    print("🛠 Заполнение истории коэффициентов для бэктеста...")
    with SessionLocal() as db:
        # Берем все завершенные матчи, у которых НЕТ коэффициентов
        finished_matches = db.query(Match).filter(Match.status == "FINISHED").all()

        count = 0
        for m in finished_matches:
            # Проверяем, есть ли уже кэфы
            existing = db.query(OddsSnapshot).filter(OddsSnapshot.match_id == m.id).first()
            if not existing:
                odds = generate_fake_odds()
                snapshot = OddsSnapshot(
                    match_id=m.id,
                    bookmaker="Historical Simulator",
                    odds_data=odds,
                    created_at=m.date - timedelta(hours=5),
                    is_closing=True
                )
                db.add(snapshot)
                count += 1

                if count % 100 == 0:
                    db.commit()
                    print(f"✅ Обработано {count} матчей...")

        db.commit()
        print(f"🎉 Готово! Добавлено {count} записей в историю.")

if __name__ == "__main__":
    fill_historical_odds()