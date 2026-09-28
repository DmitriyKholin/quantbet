from collections import defaultdict
from datetime import datetime

from sqlalchemy.orm import Session

from src.analysis.ai_analyst import analyze_with_llm
from src.analysis.risk_manager import evaluate_bet_decision
from src.db.database import SessionLocal
from src.db.models import BetDecision, Match
from src.utils.logger import logger
from src.utils.time_utils import utc_now


def save_bet_decision(db: Session, bet: dict, ai_data: dict, decision: dict, bankroll: float = 100000) -> BetDecision:
    action = decision["action"]
    stake_pct = decision["final_stake_pct"]
    stake_amount = bankroll * stake_pct if action in ["ALLOW", "REDUCE"] else 0.0
    status = "placed" if stake_amount > 0 else "skipped"
    match_id = int(bet["match_id"])
    bet_type = str(bet["bet_type"])

    existing_bet = db.query(BetDecision).filter(
        BetDecision.match_id == match_id,
        BetDecision.bet_type == bet_type
    ).first()

    if existing_bet:
        if existing_bet.status == "settled":
            logger.info(f"⏭️ Ставка {bet_type} на матч {match_id} уже рассчитана (settled). Игнорируем апдейт.")
            return existing_bet

        logger.info(f"🔄 Ставка {bet_type} на матч {match_id} обновляется (Upsert).")
        existing_bet.market_type = str(bet.get("market_type") or "")
        existing_bet.selection_name = str(bet.get("selection_name") or bet_type)
        existing_bet.raw_model_prob = float(bet["raw_model_prob"])
        existing_bet.calibrated_prob = float(bet.get("calibrated_prob", bet["raw_model_prob"]))
        existing_bet.market_prob = float(bet["market_prob"])
        existing_bet.shrinkage_weight = float(bet["shrinkage_weight"])
        existing_bet.model_prob = float(bet["final_prob"])
        existing_bet.available_odd = float(bet["available_odd"])
        existing_bet.edge_calculated = float(bet["edge"])
        existing_bet.llm_uncertainty = float(ai_data.get("uncertainty_score", 0.5))
        existing_bet.llm_reason = str(ai_data.get("detailed_reason", ""))
        existing_bet.action = str(action)
        existing_bet.recommended_stake_pct = float(stake_pct)
        existing_bet.stake_amount = float(stake_amount)
        existing_bet.bankroll_at_decision = float(bankroll)
        existing_bet.status = status
        existing_bet.calibration_version = bet.get("calibration_version")

        if status == "placed" and not existing_bet.placed_at:
            existing_bet.placed_at = utc_now()

        db.commit()
        db.refresh(existing_bet)
        return existing_bet

    new_dec = BetDecision(
        match_id=match_id,
        bet_type=bet_type,
        market_type=str(bet.get("market_type") or ""),
        selection_name=str(bet.get("selection_name") or bet_type),
        raw_model_prob=float(bet["raw_model_prob"]),
        calibrated_prob=float(bet.get("calibrated_prob", bet["raw_model_prob"])),
        market_prob=float(bet["market_prob"]),
        model_prob=float(bet["final_prob"]),
        shrinkage_weight=float(bet["shrinkage_weight"]),
        available_odd=float(bet["available_odd"]),
        edge_calculated=float(bet["edge"]),
        llm_uncertainty=float(ai_data.get("uncertainty_score", 0.5)),
        llm_reason=str(ai_data.get("detailed_reason", "")),
        action=str(action),
        recommended_stake_pct=float(stake_pct),
        stake_amount=float(stake_amount),
        bankroll_at_decision=float(bankroll),
        status=status,
        placed_at=utc_now() if status == "placed" else None,
        calibration_version=bet.get("calibration_version"),
    )
    db.add(new_dec)
    db.commit()
    db.refresh(new_dec)
    return new_dec


def settle_finished_bets(db: Session) -> int:
    pending_bets = db.query(BetDecision).join(Match).filter(
        BetDecision.status == "placed",
        Match.status.in_(["FINISHED", "AWARDED"])
    ).all()

    if not pending_bets:
        return 0

    settled_count = 0

    for b in pending_bets:
        match = b.match
        if match.home_score is None or match.away_score is None:
            continue

        is_win = False
        total_goals = int(match.home_score) + int(match.away_score)

        if b.bet_type == "П1" and match.home_score > match.away_score:
            is_win = True
        elif b.bet_type == "X" and match.home_score == match.away_score:
            is_win = True
        elif b.bet_type == "П2" and match.home_score < match.away_score:
            is_win = True
        elif b.bet_type == "1X" and match.home_score >= match.away_score:
            is_win = True
        elif b.bet_type == "X2" and match.home_score <= match.away_score:
            is_win = True
        elif b.bet_type == "12" and match.home_score != match.away_score:
            is_win = True
        elif b.bet_type == "ТБ 2.5" and total_goals > 2.5:
            is_win = True
        elif b.bet_type == "ТМ 2.5" and total_goals < 2.5:
            is_win = True

        if is_win:
            b.pnl = b.stake_amount * (b.available_odd - 1.0)
        else:
            b.pnl = -b.stake_amount

        b.result_hit = 1 if is_win else 0
        b.status = "settled"
        b.settled_at = utc_now()
        settled_count += 1

        logger.info(
            f"💰 РАСЧЕТ СТАВКИ (ID {b.id}) | Матч {match.home_team.name} vs {match.away_team.name} | "
            f"Исход: {b.bet_type} | Результат: {'ВЫИГРЫШ ✅' if is_win else 'ПРОИГРЫШ ❌'} | PnL: {b.pnl:+.2f}"
        )

    db.commit()
    return settled_count


def _build_ai_context_from_bet(bet: dict) -> dict:
    return {
        "context_type": "value_bet",
        "match_id": bet.get("match_id"),
        "league_name": bet.get("league_name"),
        "league_code": bet.get("league_code"),
        "available_odd": bet.get("available_odd"),
        "edge": bet.get("edge"),
        "raw_model_prob": bet.get("raw_model_prob"),
        "calibrated_prob": bet.get("calibrated_prob"),
        "market_prob": bet.get("market_prob"),
        "final_prob": bet.get("final_prob"),
        "shrinkage_weight": bet.get("shrinkage_weight"),
        "base_kelly_stake": bet.get("base_kelly_stake"),
        "market_margin_pct": bet.get("market_margin_pct"),
        "hours_to_kickoff": bet.get("hours_to_kickoff"),
        "home_xg": bet.get("home_xg"),
        "away_xg": bet.get("away_xg"),
        "blend_weights": bet.get("blend_weights"),
        "source_note": bet.get("source_note"),
        "h_str": bet.get("h_str"),
        "a_str": bet.get("a_str"),
        "market_type": bet.get("market_type"),
        "selection_name": bet.get("selection_name"),
        "calibration_version": bet.get("calibration_version"),
    }


def _build_ai_context_from_match(match_context: dict | None) -> dict:
    if not match_context:
        return {"context_type": "match_analysis"}

    return {
        "context_type": "match_analysis",
        "match_id": match_context.get("match_id"),
        "league_name": match_context.get("league_name"),
        "league_code": match_context.get("league_code"),
        "available_odd": match_context.get("available_odd"),
        "edge": match_context.get("edge"),
        "raw_model_prob": match_context.get("raw_model_prob"),
        "calibrated_prob": match_context.get("calibrated_prob"),
        "market_prob": match_context.get("market_prob"),
        "final_prob": match_context.get("final_prob"),
        "shrinkage_weight": match_context.get("shrinkage_weight"),
        "market_margin_pct": match_context.get("market_margin_pct"),
        "hours_to_kickoff": match_context.get("hours_to_kickoff"),
        "home_xg": match_context.get("home_xg"),
        "away_xg": match_context.get("away_xg"),
        "blend_weights": match_context.get("blend_weights"),
        "source_note": match_context.get("source_note"),
        "h_str": match_context.get("h_str"),
        "a_str": match_context.get("a_str"),
        "bk_odds": match_context.get("bk_odds"),
        "prob_1": match_context.get("prob_1"),
        "prob_x": match_context.get("prob_x"),
        "prob_2": match_context.get("prob_2"),
        "btts_yes": match_context.get("btts_yes"),
        "over_25": match_context.get("over_25"),
        "market_type": match_context.get("market_type"),
        "selection_name": match_context.get("selection_name"),
        "calibration_version": match_context.get("calibration_version"),
        "structured_absences_priority": match_context.get("structured_absences_priority"),
        "home_absences": match_context.get("home_absences"),
        "away_absences": match_context.get("away_absences"),
        "absence_instruction": match_context.get("absence_instruction"),
        "value_1x2": match_context.get("value_1x2"),
        "model_probs_note": match_context.get("model_probs_note"),
        "team_news_context": match_context.get("team_news_context"),
        "home_absences": match_context.get("home_absences"),
        "away_absences": match_context.get("away_absences"),
        "home_doubtful": match_context.get("home_doubtful"),
        "away_doubtful": match_context.get("away_doubtful"),
        "home_suspensions": match_context.get("home_suspensions"),
        "away_suspensions": match_context.get("away_suspensions"),
        "staff_absences": match_context.get("staff_absences"),

    }


def get_match_ai_summary(
    match_name: str,
    match_date,
    refresh_forced: bool = False,
    match_context: dict | None = None,
    request_meta: dict | None = None,
) -> dict:
    return analyze_with_llm(
        match_name,
        "Match Analysis",
        match_date,
        refresh_forced=refresh_forced,
        extra_context=_build_ai_context_from_match(match_context),
        request_meta=request_meta,
    )


def process_and_save_bet(bet: dict, bankroll: float = 100000, use_ai: bool = True) -> dict:
    with SessionLocal() as db:
        if use_ai:
            ai_data = analyze_with_llm(
                bet["match_name"],
                bet["bet_type"],
                bet.get("match_date"),
                extra_context=_build_ai_context_from_bet(bet),
                request_meta=bet.get("request_meta"),
            )
        else:
            ai_data = {
                "uncertainty_score": 0.5,
                "injuries_risk": "unknown",
                "llm_reason": "AI disabled for background pipeline",
                "detailed_reason": "AI disabled for background pipeline",
                "confidence_score": 0.0,
                "lineup_confirmed": False,
                "news_freshness_hours": 999,
                "source_count": 0,
                "cache_status": "disabled",
            }

        decision = evaluate_bet_decision(
            edge=bet["edge"],
            prob=bet["final_prob"],
            odd=bet["available_odd"],
            llm_data=ai_data,
            db=db
        )

        saved_bet = save_bet_decision(db=db, bet=bet, ai_data=ai_data, decision=decision, bankroll=bankroll)
        already_settled = saved_bet.status == "settled"

        return {
            "decision": decision,
            "status": saved_bet.status,
            "already_settled": already_settled,
            "bet_id": saved_bet.id,
            "stake_amount": saved_bet.stake_amount,
            "placed_at": saved_bet.placed_at.isoformat() if saved_bet.placed_at else None,
            "llm_uncertainty": saved_bet.llm_uncertainty,
            "llm_reason": saved_bet.llm_reason,
            "injuries_risk": ai_data.get("injuries_risk", "unknown"),
            "confidence_score": ai_data.get("confidence_score", 0.0),
            "lineup_confirmed": ai_data.get("lineup_confirmed", False),
            "news_freshness_hours": ai_data.get("news_freshness_hours", 999),
            "source_count": ai_data.get("source_count", 0),
            "detailed_reason": ai_data.get("detailed_reason", saved_bet.llm_reason or ""),
            "cache_status": ai_data.get("cache_status", "unknown"),
        }


def get_clv_history(limit: int = 50, offset: int = 0) -> list:
    with SessionLocal() as db:
        clv_bets = db.query(BetDecision, Match).join(Match).filter(
            BetDecision.clv_pct != None
        ).order_by(BetDecision.timestamp.desc()).offset(offset).limit(limit).all()

        return [{
            "Дата": bet.timestamp.strftime("%Y-%m-%d"),
            "Матч": f"{match.home_team.name} vs {match.away_team.name}" if match.home_team and match.away_team else f"Match {match.id}",
            "Исход": bet.bet_type,
            "Взят": round(bet.available_odd, 2),
            "Закрытие": round(bet.closing_odd, 2),
            "CLV (%)": bet.clv_pct * 100,
            "Статус": bet.status.upper()
        } for bet, match in clv_bets]


def get_clv_summary() -> dict:
    with SessionLocal() as db:
        clv_bets = db.query(BetDecision.clv_pct).filter(BetDecision.clv_pct.isnot(None)).all()
        total = len(clv_bets)

        if total == 0:
            return {"avg_clv": 0.0, "positive_clv_share": 0.0, "total_samples": 0}

        avg_clv = sum(b[0] for b in clv_bets) / total
        positive_count = sum(1 for b in clv_bets if b[0] > 0)
        positive_share = (positive_count / total) * 100

        return {
            "avg_clv": avg_clv * 100,
            "positive_clv_share": positive_share,
            "total_samples": total
        }


def get_backtest_analytics(limit: int = 5000) -> dict:
    with SessionLocal() as db:
        bets = db.query(BetDecision).filter(
            BetDecision.status == "settled"
        ).order_by(BetDecision.settled_at.asc(), BetDecision.id.asc()).limit(limit).all()

        if not bets:
            return {
                "clv_distribution": [],
                "monthly_roi": [],
                "win_loss_streaks": [],
                "confidence_bucket_performance": [],
                "uncertainty_bucket_performance": [],
            }

        clv_distribution = []
        monthly_map = defaultdict(lambda: {"profit": 0.0, "stake": 0.0, "bets": 0})
        streaks = []
        confidence_buckets = {
            "0-40%": {"profit": 0.0, "stake": 0.0, "bets": 0, "wins": 0},
            "40-55%": {"profit": 0.0, "stake": 0.0, "bets": 0, "wins": 0},
            "55-65%": {"profit": 0.0, "stake": 0.0, "bets": 0, "wins": 0},
            "65-75%": {"profit": 0.0, "stake": 0.0, "bets": 0, "wins": 0},
            "75-100%": {"profit": 0.0, "stake": 0.0, "bets": 0, "wins": 0},
        }
        uncertainty_buckets = {
            "0.00-0.30": {"profit": 0.0, "stake": 0.0, "bets": 0, "wins": 0},
            "0.31-0.50": {"profit": 0.0, "stake": 0.0, "bets": 0, "wins": 0},
            "0.51-0.70": {"profit": 0.0, "stake": 0.0, "bets": 0, "wins": 0},
            "0.71-1.00": {"profit": 0.0, "stake": 0.0, "bets": 0, "wins": 0},
        }

        current_streak = 0
        current_streak_type = None

        for bet in bets:
            profit = float(bet.pnl or 0.0)
            stake = float(bet.stake_amount or 0.0)
            is_win = profit > 0

            if bet.clv_pct is not None:
                clv_distribution.append({
                    "bet_id": bet.id,
                    "clv_pct": round(float(bet.clv_pct) * 100, 2),
                    "bet_type": bet.bet_type,
                    "market_type": bet.market_type,
                })

            settled_dt = bet.settled_at or bet.timestamp
            month_key = settled_dt.strftime("%Y-%m")
            monthly_map[month_key]["profit"] += profit
            monthly_map[month_key]["stake"] += stake
            monthly_map[month_key]["bets"] += 1

            confidence_score = float((bet.model_prob or 0.0) * 100.0)
            if confidence_score < 40:
                conf_bucket = "0-40%"
            elif confidence_score < 55:
                conf_bucket = "40-55%"
            elif confidence_score < 65:
                conf_bucket = "55-65%"
            elif confidence_score < 75:
                conf_bucket = "65-75%"
            else:
                conf_bucket = "75-100%"

            confidence_buckets[conf_bucket]["profit"] += profit
            confidence_buckets[conf_bucket]["stake"] += stake
            confidence_buckets[conf_bucket]["bets"] += 1
            if is_win:
                confidence_buckets[conf_bucket]["wins"] += 1

            uncertainty = float(bet.llm_uncertainty if bet.llm_uncertainty is not None else 0.5)
            if uncertainty <= 0.30:
                un_bucket = "0.00-0.30"
            elif uncertainty <= 0.50:
                un_bucket = "0.31-0.50"
            elif uncertainty <= 0.70:
                un_bucket = "0.51-0.70"
            else:
                un_bucket = "0.71-1.00"

            uncertainty_buckets[un_bucket]["profit"] += profit
            uncertainty_buckets[un_bucket]["stake"] += stake
            uncertainty_buckets[un_bucket]["bets"] += 1
            if is_win:
                uncertainty_buckets[un_bucket]["wins"] += 1

            result_type = "win" if is_win else "loss"
            if current_streak_type == result_type:
                current_streak += 1
            else:
                if current_streak_type is not None:
                    streaks.append({"type": current_streak_type, "length": current_streak})
                current_streak_type = result_type
                current_streak = 1

        if current_streak_type is not None:
            streaks.append({"type": current_streak_type, "length": current_streak})

        monthly_roi = []
        for month, data in sorted(monthly_map.items()):
            stake = data["stake"]
            roi = (data["profit"] / stake * 100.0) if stake > 0 else 0.0
            monthly_roi.append({
                "month": month,
                "profit": round(data["profit"], 2),
                "stake": round(stake, 2),
                "bets": data["bets"],
                "roi_pct": round(roi, 2),
            })

        confidence_bucket_performance = []
        for bucket, data in confidence_buckets.items():
            stake = data["stake"]
            bets_count = data["bets"]
            roi = (data["profit"] / stake * 100.0) if stake > 0 else 0.0
            win_rate = (data["wins"] / bets_count * 100.0) if bets_count > 0 else 0.0
            confidence_bucket_performance.append({
                "bucket": bucket,
                "profit": round(data["profit"], 2),
                "stake": round(stake, 2),
                "bets": bets_count,
                "win_rate": round(win_rate, 2),
                "roi_pct": round(roi, 2),
            })

        uncertainty_bucket_performance = []
        for bucket, data in uncertainty_buckets.items():
            stake = data["stake"]
            bets_count = data["bets"]
            roi = (data["profit"] / stake * 100.0) if stake > 0 else 0.0
            win_rate = (data["wins"] / bets_count * 100.0) if bets_count > 0 else 0.0
            uncertainty_bucket_performance.append({
                "bucket": bucket,
                "profit": round(data["profit"], 2),
                "stake": round(stake, 2),
                "bets": bets_count,
                "win_rate": round(win_rate, 2),
                "roi_pct": round(roi, 2),
            })

        return {
            "clv_distribution": clv_distribution,
            "monthly_roi": monthly_roi,
            "win_loss_streaks": streaks,
            "confidence_bucket_performance": confidence_bucket_performance,
            "uncertainty_bucket_performance": uncertainty_bucket_performance,
        }
