from src.db.database import SessionLocal
from src.db.models import Match, OddsSnapshot, Team, League
from src.services.odds_service import get_latest_market_odds


def main(limit: int = 30):
    with SessionLocal() as db:
        upcoming_matches = (
            db.query(Match)
            .filter(Match.status.in_(["SCHEDULED", "TIMED"]))
            .order_by(Match.date.asc())
            .limit(limit)
            .all()
        )

        if not upcoming_matches:
            print("Нет предстоящих матчей.")
            return

        print("=" * 120)
        print("ПРОВЕРКА ПОКРЫТИЯ ODDS ДЛЯ ПРЕДСТОЯЩИХ МАТЧЕЙ")
        print("=" * 120)

        for match in upcoming_matches:
            home_team = db.query(Team).filter(Team.id == match.home_team_id).first()
            away_team = db.query(Team).filter(Team.id == match.away_team_id).first()
            league = db.query(League).filter(League.id == match.league_id).first()

            match_name = f"{home_team.name if home_team else match.home_team_id} vs {away_team.name if away_team else match.away_team_id}"
            league_code = league.code if league else "UNKNOWN"

            snaps = (
                db.query(OddsSnapshot)
                .filter(
                    OddsSnapshot.match_id == match.id,
                    OddsSnapshot.is_mock == False
                )
                .order_by(OddsSnapshot.created_at.desc())
                .all()
            )

            merged = get_latest_market_odds(db, match.id, prefer_sharp=True)

            print(f"\nMATCH ID: {match.id}")
            print(f"LEAGUE: {league_code}")
            print(f"MATCH: {match_name}")
            print(f"DATE : {match.date}")
            print(f"SNAPS: {len(snaps)}")

            if snaps:
                print("BOOKMAKERS / KEYS:")
                for snap in snaps[:10]:
                    keys = list((snap.odds_data or {}).keys())
                    print(f"  - {snap.bookmaker} | {snap.created_at} | keys={keys}")
            else:
                print("BOOKMAKERS / KEYS: []")

            print(f"MERGED_ODDS: {merged}")

        print("\n" + "=" * 120)


if __name__ == "__main__":
    main()