import math


def remove_margin(bk_odds: dict):
    """
    Снимает маржу с 1X2 рынка.
    Возвращает no-vig вероятности home/draw/away и margin_pct.
    """
    if not bk_odds:
        return None

    h = float(bk_odds.get("home_win") or 0)
    d = float(bk_odds.get("draw") or 0)
    a = float(bk_odds.get("away_win") or 0)

    if h <= 1 or a <= 1:
        return None

    # Иногда draw может отсутствовать в кубковых/нестандартных рынках.
    # Для 1X2 это плохо, но не роняем пайплайн.
    d = d if d > 1 else 1e9

    total_inv = (1 / h) + (1 / d) + (1 / a)
    if total_inv <= 0 or not math.isfinite(total_inv):
        return None

    margin = total_inv - 1

    return {
        "market_prob_h": (1 / h) / total_inv,
        "market_prob_x": (1 / d) / total_inv,
        "market_prob_a": (1 / a) / total_inv,
        "margin_pct": margin * 100,
    }


def remove_binary_margin(odd_a: float, odd_b: float):
    """
    Снимает маржу с бинарного рынка: over/under, yes/no и т.п.
    """
    try:
        a = float(odd_a or 0)
        b = float(odd_b or 0)
    except Exception:
        return None

    if a <= 1 or b <= 1:
        return None

    total_inv = (1 / a) + (1 / b)
    if total_inv <= 0 or not math.isfinite(total_inv):
        return None

    return {
        "market_prob_a": (1 / a) / total_inv,
        "market_prob_b": (1 / b) / total_inv,
        "margin_pct": (total_inv - 1) * 100,
    }


def calculate_edge(model_prob: float, available_odd: float) -> float:
    """
    Математическое ожидание:
    edge = p * odds - 1
    """
    try:
        model_prob = float(model_prob)
        available_odd = float(available_odd)
    except Exception:
        return -1.0

    if available_odd <= 1:
        return -1.0

    if model_prob <= 0 or model_prob >= 1:
        return -1.0

    return (model_prob * available_odd) - 1


def fractional_kelly(edge: float, odd: float, fraction: float = 0.25) -> float:
    """
    Дробный Kelly.
    """
    try:
        edge = float(edge)
        odd = float(odd)
    except Exception:
        return 0.0

    if edge <= 0 or odd <= 1:
        return 0.0

    b = odd - 1
    full_kelly = edge / b
    if not math.isfinite(full_kelly):
        return 0.0

    return max(0.0, full_kelly * fraction)


def get_dynamic_shrinkage(hours_to_kickoff: float) -> float:
    """
    Чем ближе матч, тем сильнее доверяем рынку.
    Возвращает вес модели в blend(model, market).
    """
    try:
        h = float(hours_to_kickoff)
    except Exception:
        h = 0.0

    if h > 72:
        return 0.38
    if h > 48:
        return 0.32
    if h > 24:
        return 0.24
    if h > 6:
        return 0.15
    return 0.08


def bayesian_shrinkage(model_prob: float, market_prob: float, confidence_weight: float) -> float:
    """
    Стягивание вероятности модели к рыночной вероятности.
    """
    try:
        model_prob = float(model_prob)
        market_prob = float(market_prob)
        confidence_weight = float(confidence_weight)
    except Exception:
        return market_prob

    confidence_weight = max(0.0, min(1.0, confidence_weight))
    p = (model_prob * confidence_weight) + (market_prob * (1 - confidence_weight))

    return max(0.0001, min(0.9999, p))
