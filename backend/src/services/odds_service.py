from datetime import timedelta

from sqlalchemy.orm import Session

from src.db.models import OddsSnapshot
from src.utils.logger import logger
from src.utils.time_utils import ensure_utc, utc_now

SHARP_BOOKMAKERS = ["Pinnacle", "Betfair", "Bet365", "Matchbook"]

# Для live value нельзя использовать линию недельной давности.
# На free API лучше меньше сигналов, но честные.
MAX_LIVE_ODDS_AGE_HOURS = 24


def _merge_snapshots(snaps: list[OddsSnapshot]) -> dict | None:
    if not snaps:
        return None

    merged = {}

    newest_created_at = None
    bookmakers = []

    # Идем от новых к старым, чтобы самое свежее значение по ключу побеждало.
    for snap in snaps:
        if newest_created_at is None or snap.created_at > newest_created_at:
            newest_created_at = snap.created_at

        if snap.bookmaker and snap.bookmaker not in bookmakers:
            bookmakers.append(snap.bookmaker)

        odds_data = snap.odds_data or {}
        for key, value in odds_data.items():
            if key not in merged and value is not None:
                merged[key] = value

    if not merged:
        return None

    if newest_created_at:
        try:
            age_hours = (utc_now() - ensure_utc(newest_created_at)).total_seconds() / 3600
        except Exception:
            age_hours = None

        merged["_odds_updated_at"] = newest_created_at.isoformat()
        merged["_odds_age_hours"] = age_hours
        merged["_odds_bookmakers"] = bookmakers[:5]

    return merged


def get_latest_market_odds(
    db: Session,
    match_id: int,
    prefer_sharp: bool = True,
    max_age_hours: int | None = MAX_LIVE_ODDS_AGE_HOURS,
) -> dict | None:
    """
    Возвращает актуальные коэффициенты для live value.

    ВАЖНО:
    Если max_age_hours задан, старые снапшоты отбрасываются.
    Это защищает от ситуации, когда 18 апреля система ставит по линии от 7 апреля.
    """
    query = db.query(OddsSnapshot).filter(
        OddsSnapshot.match_id == int(match_id),
        OddsSnapshot.is_mock == False,
    )

    if max_age_hours is not None:
        cutoff = utc_now() - timedelta(hours=int(max_age_hours))
        query = query.filter(OddsSnapshot.created_at >= cutoff)

    snaps = query.order_by(OddsSnapshot.created_at.desc()).all()

    if not snaps:
        logger.debug(
            f"Свежих odds не найдено | match_id={match_id} | "
            f"max_age_hours={max_age_hours}"
        )
        return None

    if prefer_sharp:
        for sharp in SHARP_BOOKMAKERS:
            sharp_snaps = [
                s for s in snaps
                if sharp.lower() in str(s.bookmaker or "").lower()
            ]
            if sharp_snaps:
                merged = _merge_snapshots(sharp_snaps)
                if merged:
                    return merged

    return _merge_snapshots(snaps)
