import json
from src.config import settings
from src.integrations.api_clients import get_retry_session

LEAGUES_MAPPING = {
    "soccer_epl": "PL",
    "soccer_spain_la_liga": "PD",
    "soccer_italy_serie_a": "SA",
    "soccer_germany_bundesliga": "BL1",
    "soccer_france_ligue_one": "FL1",
    "soccer_uefa_champs_league": "CL",
    "soccer_fifa_world_cup": "WC",
}


def fetch_market(sport_key: str, market_key: str):
    session = get_retry_session(retries=3, backoff_factor=2)
    url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds"
    params = {
        "apiKey": settings.ODDS_API_KEY,
        "regions": "eu",
        "markets": market_key,
        "oddsFormat": "decimal"
    }
    response = session.get(url, params=params, timeout=20)
    response.raise_for_status()
    return response.json()


def main():
    # Можешь поменять на любую лигу
    sport_key = "soccer_epl"

    print("=" * 120)
    print(f"DEBUG RAW MARKETS FOR: {sport_key}")
    print("=" * 120)

    for market_key in ["h2h", "spreads", "totals"]:
        print(f"\n\n### MARKET = {market_key} ###")
        try:
            data = fetch_market(sport_key, market_key)
        except Exception as e:
            print(f"ERROR: {e}")
            continue

        if not isinstance(data, list) or not data:
            print("EMPTY DATA")
            continue

        print(f"EVENTS COUNT: {len(data)}")

        for event in data[:3]:
            print("-" * 120)
            print(f"EVENT ID     : {event.get('id')}")
            print(f"HOME / AWAY  : {event.get('home_team')} vs {event.get('away_team')}")
            print(f"COMMENCE     : {event.get('commence_time')}")
            print(f"BOOKMAKERS   : {len(event.get('bookmakers', []))}")

            for bookmaker in event.get("bookmakers", [])[:5]:
                print(f"  BOOKMAKER: {bookmaker.get('title')}")
                for market in bookmaker.get("markets", []):
                    print(f"    MARKET KEY: {market.get('key')}")
                    print("    OUTCOMES:")
                    for outcome in market.get("outcomes", []):
                        print(f"      {json.dumps(outcome, ensure_ascii=False)}")

    print("\n" + "=" * 120)


if __name__ == "__main__":
    main()