from datetime import datetime, timedelta, timezone
from src.db.database import SessionLocal
from src.db.models import BetDecision, Match, OddsSnapshot

def simulate():
    print("🪄 Имитация движения линии (Прогруз после нашей ставки)...")
    with SessionLocal() as db:
        bet = db.query(BetDecision).filter(BetDecision.closing_odd == None).first()
        if not bet:
            print("❌ Нет открытых ставок для симуляции.")
            return

        match = db.query(Match).filter(Match.id == bet.match_id).first()
        match.date = datetime.now(timezone.utc) - timedelta(minutes=10)

        new_odd = round(bet.available_odd - 0.20, 2)
        fake_odds = {
            "home_win": new_odd if bet.bet_type == 'П1' else 3.50,
            "draw": new_odd if bet.bet_type == 'X' else 3.10,
            "away_win": new_odd if bet.bet_type == 'П2' else 3.50
        }

        new_snap = OddsSnapshot(
            match_id=match.id,
            bookmaker="Pinnacle (Simulated closing line)",
            odds_data=fake_odds
        )
        db.add(new_snap)
        db.commit()

        print(f"✅ Сымитировали закрытие линии для {bet.bet_type}.")
        print(f"📉 Наш кэф был: {bet.available_odd} -> Кэф перед матчем упал до: {new_odd}")
        print("🚀 Теперь запусти: python -m src.analysis.clv_tracker")

if __name__ == "__main__":
    simulate()