import os
import time
from datetime import datetime, timezone

import redis

from src.config import settings
from src.ingestion.fetch_odds import LEAGUES_MAPPING, fetch_odds_for_league
from src.services.odds_budget_service import get_budget_snapshot, check_budget


def redis_url() -> str:
    return (
        os.getenv("REDIS_URL")
        or getattr(settings, "REDIS_URL", None)
        or "redis://redis:6379/0"
    )


def redis_client() -> redis.Redis:
    return redis.Redis.from_url(redis_url(), decode_responses=True)


def cursor_key() -> str:
    snap = get_budget_snapshot()
    return f"{snap['prefix']}:league_round_robin_cursor"


def sleep_seconds() -> float:
    try:
        return float(os.getenv("ODDS_LEAGUE_SLEEP_SECONDS", "2"))
    except Exception:
        return 2.0


def get_all_leagues() -> list[tuple[str, str]]:
    items = list(LEAGUES_MAPPING.items())

    include_raw = os.getenv("ODDS_INCLUDE_LEAGUES", "").strip()
    exclude_raw = os.getenv("ODDS_EXCLUDE_LEAGUES", "").strip()

    include = {x.strip() for x in include_raw.split(",") if x.strip()}
    exclude = {x.strip() for x in exclude_raw.split(",") if x.strip()}

    if include:
        items = [(sport_key, db_code) for sport_key, db_code in items if db_code in include]

    if exclude:
        items = [(sport_key, db_code) for sport_key, db_code in items if db_code not in exclude]

    return items


def main() -> None:
    r = redis_client()
    leagues = get_all_leagues()

    if not leagues:
        print("No leagues found in LEAGUES_MAPPING")
        return

    key = cursor_key()

    try:
        cursor = int(r.get(key) or 0)
    except Exception:
        cursor = 0

    cursor = cursor % len(leagues)

    ordered = leagues[cursor:] + leagues[:cursor]

    print("Started odds round-robin refresh")
    print("UTC:", datetime.now(timezone.utc).isoformat())
    print("Total leagues:", len(leagues))
    print("Start cursor:", cursor)
    print("Budget before:", get_budget_snapshot())

    attempted = 0
    fetched = 0
    skipped_budget = 0

    for offset, (sport_key, db_code) in enumerate(ordered):
        allowed, reason, snap = check_budget(estimated_cost=1)

        if not allowed:
            print(
                "Budget stopped refresh:",
                reason,
                "| daily:",
                f"{snap.get('daily_spent')}/{snap.get('daily_budget')}",
                "| monthly:",
                f"{snap.get('effective_monthly_spent')}/{snap.get('monthly_budget')}",
                "| remote_remaining:",
                snap.get("remote_remaining"),
            )
            skipped_budget += 1
            break

        current_index = (cursor + offset) % len(leagues)
        next_index = (current_index + 1) % len(leagues)

        print(f"Fetching [{current_index + 1}/{len(leagues)}]: {sport_key} -> {db_code}")

        before = get_budget_snapshot()

        try:
            fetch_odds_for_league(sport_key, db_code)
            fetched += 1
        except Exception as e:
            print(f"ERROR {db_code}: {e}")

        attempted += 1

        # Cursor двигаем после каждой попытки, чтобы не застревать на проблемной лиге.
        r.set(key, next_index)

        after = get_budget_snapshot()
        print(
            "Budget:",
            f"daily {after.get('daily_spent')}/{after.get('daily_budget')}",
            "| monthly",
            f"{after.get('effective_monthly_spent')}/{after.get('monthly_budget')}",
            "| remote_remaining",
            after.get("remote_remaining"),
            "| spent_delta",
            after.get("daily_spent", 0) - before.get("daily_spent", 0),
        )

        time.sleep(sleep_seconds())

    print("Finished odds round-robin refresh")
    print("Attempted leagues:", attempted)
    print("Fetched leagues:", fetched)
    print("Skipped by budget:", skipped_budget)
    print("Next cursor:", r.get(key))
    print("Budget after:", get_budget_snapshot())


if __name__ == "__main__":
    main()
