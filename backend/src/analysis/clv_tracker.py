from datetime import datetime, timedelta, timezone

from sqlalchemy import and_
from sqlalchemy.orm import Session

from src.db.database import SessionLocal
from src.db.models import BetDecision, Match, OddsSnapshot
from src.utils.logger import logger
from src.utils.time_utils import ensure_utc

SHARP_BOOKMAKERS = ["Pinnacle", "Betfair", "Bet365", "Matchbook"]

# Для free API не всегда будет снапшот за 1-5 минут до старта.
# Поэтому preferred window шире, но всё равно это должна быть линия после входа.
CLOSING_LOOKBACK_MINUTES = 60
MATCH_START_GRACE_MINUTES = 5

# Если нет снапшота в последнем часу, допускаем fallback не старше 24 часов до kickoff.
# Но строго после placed_at.
FALLBACK_MAX_HOURS_BEFORE_KICKOFF = 24
MIN_MINUTES_AFTER_ENTRY = 5


BET_TYPE_TO_ODD_KEY = {
    "П1": "home_win",
    "X": "draw",
    "П2": "away_win",
    "ТБ 2.5": "total_over_2_5",
    "ТМ 2.5": "total_under_2_5",
    "1X": "double_chance_1x",
    "X2": "double_chance_x2",
    "12": "double_chance_12",
}


def get_odd_key_for_bet_type(bet_type: str) -> str | None:
    return BET_TYPE_TO_ODD_KEY.get(str(bet_type or "").strip())


def _snapshot_has_key(snap: OddsSnapshot, required_odd_key: str | None) -> bool:
    if not required_odd_key:
        return True

    try:
        value = (snap.odds_data or {}).get(required_odd_key)
        return value is not None and float(value) > 1.0
    except Exception:
        return False


def _pick_preferred_snapshot(
    snaps: list[OddsSnapshot],
    required_odd_key: str | None = None,
) -> OddsSnapshot | None:
    if not snaps:
        return None

    eligible = [s for s in snaps if _snapshot_has_key(s, required_odd_key)]
    if not eligible:
        return None

    for sharp_bookie in SHARP_BOOKMAKERS:
        for snap in eligible:
            if sharp_bookie.lower() in str(snap.bookmaker or "").lower():
                return snap

    return eligible[0]


def get_closing_odds(
    db: Session,
    match_id: int,
    match_date: datetime,
    placed_at: datetime,
    required_odd_key: str | None = None,
):
    """
    Возвращает closing-like snapshot.

    Строгое правило:
    - snapshot должен быть после placed_at + MIN_MINUTES_AFTER_ENTRY;
    - snapshot должен быть до kickoff + grace;
    - preferred: последний час до kickoff;
    - fallback: не старше 24 часов до kickoff.
    """
    match_date = ensure_utc(match_date)
    placed_at = ensure_utc(placed_at)

    if not match_date or not placed_at:
        return None

    min_valid_snapshot_time = placed_at + timedelta(minutes=MIN_MINUTES_AFTER_ENTRY)

    preferred_window_start = match_date - timedelta(minutes=CLOSING_LOOKBACK_MINUTES)
    preferred_window_end = match_date + timedelta(minutes=MATCH_START_GRACE_MINUTES)

    # Нельзя брать снапшот раньше входа.
    effective_preferred_start = max(preferred_window_start, min_valid_snapshot_time)

    preferred_snaps = db.query(OddsSnapshot).filter(
        and_(
            OddsSnapshot.match_id == int(match_id),
            OddsSnapshot.is_mock == False,
            OddsSnapshot.created_at >= effective_preferred_start,
            OddsSnapshot.created_at <= preferred_window_end,
        )
    ).order_by(OddsSnapshot.created_at.desc()).all()

    preferred_snap = _pick_preferred_snapshot(preferred_snaps, required_odd_key)
    if preferred_snap:
        return preferred_snap

    # Fallback для free API: последний снапшот после входа, но не слишком старый относительно kickoff.
    fallback_window_start = max(
        match_date - timedelta(hours=FALLBACK_MAX_HOURS_BEFORE_KICKOFF),
        min_valid_snapshot_time,
    )

    fallback_snaps = db.query(OddsSnapshot).filter(
        and_(
            OddsSnapshot.match_id == int(match_id),
            OddsSnapshot.is_mock == False,
            OddsSnapshot.created_at >= fallback_window_start,
            OddsSnapshot.created_at <= preferred_window_end,
        )
    ).order_by(OddsSnapshot.created_at.desc()).all()

    return _pick_preferred_snapshot(fallback_snaps, required_odd_key)


def update_clv():
    logger.info("🔍 ЗАПУСК CLV ТРЕКЕРА (strict market-aware)...")

    with SessionLocal() as db:
        pending_bets = db.query(BetDecision).filter(
            BetDecision.closing_odd == None,
            BetDecision.status.in_(["placed", "settled"]),
        ).all()

        if not pending_bets:
            logger.info("✅ Нет ставок для CLV-обновления.")
            return

        logger.info(f"⏳ Найдено {len(pending_bets)} ставок ожидающих фиксации CLV.")

        updated_count = 0
        skipped_not_ready = 0
        skipped_no_key = 0
        skipped_no_entry_time = 0
        skipped_no_closing = 0

        now_utc = ensure_utc(datetime.now(timezone.utc))

        for bet in pending_bets:
            odd_key = get_odd_key_for_bet_type(bet.bet_type)
            if not odd_key:
                skipped_no_key += 1
                logger.warning(
                    f"⚠️ Неизвестный bet_type для CLV | "
                    f"bet_id={bet.id} | bet_type={bet.bet_type}"
                )
                continue

            if not bet.placed_at:
                skipped_no_entry_time += 1
                continue

            match = db.query(Match).filter(Match.id == bet.match_id).first()
            if not match:
                continue

            match_date_utc = ensure_utc(match.date)
            clv_ready_time = match_date_utc + timedelta(minutes=MATCH_START_GRACE_MINUTES)

            if not (
                match.status in ["FINISHED", "AWARDED", "IN_PLAY", "PAUSED"]
                or clv_ready_time <= now_utc
            ):
                skipped_not_ready += 1
                continue

            closing_snap = get_closing_odds(
                db=db,
                match_id=match.id,
                match_date=match_date_utc,
                placed_at=bet.placed_at,
                required_odd_key=odd_key,
            )

            if not closing_snap or not closing_snap.odds_data:
                skipped_no_closing += 1
                logger.info(
                    f"ℹ️ CLV не зафиксирован: нет снапшота после входа | "
                    f"bet_id={bet.id} | match_id={match.id} | bet_type={bet.bet_type} | "
                    f"placed_at={bet.placed_at} | kickoff={match_date_utc}"
                )
                continue

            try:
                closing_price = float(closing_snap.odds_data.get(odd_key))
            except Exception:
                closing_price = None

            if not closing_price or closing_price <= 1.0:
                skipped_no_closing += 1
                continue

            bet.closing_odd = closing_price
            bet.clv_pct = (float(bet.available_odd) / closing_price) - 1.0

            # Помечаем closing только для визуальной отладки.
            db.query(OddsSnapshot).filter(
                OddsSnapshot.match_id == match.id
            ).update({"is_closing": False})

            closing_snap.is_closing = True
            updated_count += 1

            logger.info(
                f"📈 CLV зафиксирован | bet_id={bet.id} | match_id={match.id} | "
                f"{bet.bet_type}/{odd_key}: {bet.available_odd} -> {closing_price} | "
                f"snap_time={closing_snap.created_at} | book={closing_snap.bookmaker} | "
                f"CLV={bet.clv_pct * 100:+.2f}%"
            )

        db.commit()

        logger.info(
            f"🎉 CLV update done | updated={updated_count}, "
            f"not_ready={skipped_not_ready}, no_key={skipped_no_key}, "
            f"no_entry_time={skipped_no_entry_time}, no_closing={skipped_no_closing}"
        )


if __name__ == "__main__":
    update_clv()
