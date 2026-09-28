from src.db.database import SessionLocal
from src.db.models import Team

def print_teams():
    with SessionLocal() as db:
        teams = db.query(Team).all()
        for t in teams:
            print(f"Имя в БД: '{t.name}' (Лига: {t.league_id})")

if __name__ == "__main__":
    print_teams()