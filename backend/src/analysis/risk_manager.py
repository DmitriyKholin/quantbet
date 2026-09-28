from sqlalchemy.orm import Session
from src.db.models import BetDecision
from src.utils.time_utils import utc_now

# --- НАСТРОЙКИ ПОРТФЕЛЬНОГО РИСКА ---
MAX_DAILY_EXPOSURE_PCT = 0.15  # Максимум 15% от банка в рынке за один день
MAX_STAKE_PER_BET_PCT = 0.05   # Максимум 5% банка на одну ставку

def check_portfolio_limits(db: Session, target_stake_pct: float) -> dict:
    today = utc_now().date()
    today_bets = db.query(BetDecision).filter(
        BetDecision.status == "placed"
    ).all()

    current_exposure = sum(
        b.recommended_stake_pct for b in today_bets
        if b.placed_at and b.placed_at.date() == today
    )

    if current_exposure + target_stake_pct > MAX_DAILY_EXPOSURE_PCT:
        return {
            "allowed": False,
            "msg": f"⛔ ПРЕДЕЛ РИСКА: Дневной лимит ({MAX_DAILY_EXPOSURE_PCT*100}%) исчерпан. Уже в рынке: {current_exposure*100:.1f}%."
        }

    return {"allowed": True, "msg": "ok"}

def evaluate_bet_decision(edge: float, prob: float, odd: float, llm_data: dict, db: Session = None) -> dict:
    uncertainty = float(llm_data.get("uncertainty_score", 0.5))
    reason = str(llm_data.get("detailed_reason", "AI не предоставил обоснования."))
    min_edge = 0.02

    if uncertainty >= 0.60:
        min_edge = 0.04

    if edge <= min_edge:
        return {"action": "BLOCK", "final_stake_pct": 0.0, "msg": f"⛔ СКИП: Edge {edge*100:.1f}% мал для хаоса {uncertainty}.\n\n📝 AI: {reason}"}

        # Келли
    b = odd - 1
    q = 1 - prob
    kelly = (b * prob - q) / b if b > 0 else 0

    if kelly <= 0:
        return {"action": "BLOCK", "final_stake_pct": 0.0, "msg": f"⛔ СКИП: Отрицательный Келли.\n\n📝 AI: {reason}"}

        # Умная Stake Policy
    if uncertainty < 0.40:
        multiplier = 1.00
        action = "ALLOW"
    elif uncertainty < 0.60:
        multiplier = 0.75
        action = "ALLOW"
    elif uncertainty < 0.75:
        multiplier = 0.50
        action = "REDUCE"
    elif uncertainty < 0.85:
        multiplier = 0.25
        action = "REDUCE"
    else:
        return {"action": "BLOCK", "final_stake_pct": 0.0, "msg": f"⛔ БЛОК: Критический уровень хаоса ({uncertainty}).\n\n📝 AI: {reason}"}

    base_fraction = 0.25
    stake = kelly * base_fraction * multiplier
    final_stake = min(stake, MAX_STAKE_PER_BET_PCT)

    if db and action in ["ALLOW", "REDUCE"]:
        portfolio_check = check_portfolio_limits(db, final_stake)
        if not portfolio_check["allowed"]:
            return {
                "action": "BLOCK_LIMIT",
                "final_stake_pct": 0.0,
                "msg": f"{portfolio_check['msg']}\n\n📝 AI: {reason}"
            }

    icon = "✅" if action == "ALLOW" else "⚠️"

    return {
        "action": action,
        "final_stake_pct": final_stake,
        "msg": f"{icon} {action}: Хаос {uncertainty} -> Множитель {multiplier}x.\n\n📝 AI: {reason}"
    }