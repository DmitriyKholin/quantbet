from datetime import datetime

from src.analysis.market_calibration import calibrate_probability, get_calibration_version
from src.analysis.quant_math import (
    remove_margin,
    remove_binary_margin,
    calculate_edge,
    fractional_kelly,
    bayesian_shrinkage,
    get_dynamic_shrinkage,
)
from src.utils.time_utils import ensure_utc

MAX_EDGE_1X2 = 0.22
MAX_EDGE_OTHER = 0.14
MAX_ODD_1X2 = 5.5
MAX_ODD_DRAW = 5.2
MAX_MARKET_MARGIN_1X2 = 8.0
MAX_MARKET_MARGIN_TOTALS = 7.0
MIN_PROB_CLAMP = 0.02
MAX_PROB_CLAMP = 0.98


def _get_market_display_meta(bet_type: str) -> tuple[str, str]:
    normalized = str(bet_type or "").strip().upper()

    if normalized.startswith("ТБ "):
        return "Тотал", str(bet_type).replace("ТБ ", "Б ")

    if normalized.startswith("ТМ "):
        return "Тотал", str(bet_type).replace("ТМ ", "М ")

    return "Исход", str(bet_type)


def _clamp_prob(p: float) -> float:
    return max(MIN_PROB_CLAMP, min(MAX_PROB_CLAMP, float(p)))


def _is_edge_allowed(bet_type: str, odd_value: float, edge: float) -> bool:
    normalized = str(bet_type or "").strip().upper()

    if normalized in {"П1", "X", "П2"}:
        if odd_value > MAX_ODD_1X2:
            return False
        return edge <= MAX_EDGE_1X2

    return edge <= MAX_EDGE_OTHER


def _safe_float(value, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def _calibrate(raw_model_prob: float, bet_type: str, league_code: str | None) -> float:
    market_type, selection_name = _get_market_display_meta(bet_type)
    return _clamp_prob(
        calibrate_probability(
            raw_prob=raw_model_prob,
            market_type=market_type,
            selection_name=selection_name,
            league_code=league_code,
        )
    )


def _market_prob_binary(
    bk_odds: dict,
    selected_key: str,
    opposite_key: str,
) -> tuple[float | None, float | None]:
    selected_odd = _safe_float(bk_odds.get(selected_key), 0.0)
    opposite_odd = _safe_float(bk_odds.get(opposite_key), 0.0)

    no_vig = remove_binary_margin(selected_odd, opposite_odd)
    if not no_vig:
        return None, None

    return float(no_vig["market_prob_a"]), float(no_vig["margin_pct"])


def get_value_bets(match_data: dict, now_utc: datetime, min_edge_pct: float = 2.0) -> list:
    values = []
    bk_odds = match_data.get("bk_odds")

    if not bk_odds or "home_win" not in bk_odds:
        return values

    market_data = remove_margin(bk_odds)
    if not market_data:
        return values

    # Явно битую отрицательную маржу лучше пропускать.
    if market_data["margin_pct"] < -1.0:
        return values

    match_dt = ensure_utc(match_data.get("match_date"))
    now_utc = ensure_utc(now_utc)
    if not match_dt or not now_utc:
        return values

    hours_to_kickoff = (match_dt - now_utc).total_seconds() / 3600

    if hours_to_kickoff < -2:
        return values

    dyn_weight = float(get_dynamic_shrinkage(hours_to_kickoff))
    calibration_version = get_calibration_version()
    league_code = match_data.get("league_code")

    def _build_value(
        bet_type: str,
        odd_value: float,
        raw_model_prob: float,
        calibrated_prob: float,
        market_prob: float,
        shrunk_prob: float,
        edge: float,
        market_margin_pct=None,
    ):
        stake = float(fractional_kelly(edge, odd_value))
        if stake <= 0:
            return None

        market_type, selection_name = _get_market_display_meta(bet_type)

        return {
            "match_id": int(match_data["match_id"]),
            "match_name": str(match_data.get("match_name") or f"Match {match_data['match_id']}"),
            "league_name": match_data.get("league_name"),
            "league_code": league_code,
            "match_date": match_data.get("match_date"),
            "bet_type": str(bet_type),
            "market_type": market_type,
            "selection_name": selection_name,
            "available_odd": float(odd_value),
            "raw_model_prob": float(raw_model_prob),
            "calibrated_prob": float(calibrated_prob),
            "market_prob": float(market_prob),
            "final_prob": float(shrunk_prob),
            "edge": float(edge),
            "base_kelly_stake": stake,
            "shrinkage_weight": dyn_weight,
            "market_margin_pct": market_margin_pct,
            "hours_to_kickoff": hours_to_kickoff,
            "home_xg": match_data.get("home_xg"),
            "away_xg": match_data.get("away_xg"),
            "blend_weights": match_data.get("blend_weights"),
            "source_note": match_data.get("source_note"),
            "h_str": match_data.get("h_str"),
            "a_str": match_data.get("a_str"),
            "calibration_version": calibration_version,
        }

    def _add_candidate(
        bet_type: str,
        odd_value: float,
        raw_model_prob: float,
        market_prob: float,
        market_margin_pct=None,
    ):
        if odd_value <= 1:
            return

        normalized_bet = str(bet_type or "").strip().upper()

        # Quality gate: не покупаем слишком маржинальные рынки.
        if market_margin_pct is not None:
            try:
                margin = float(market_margin_pct)
                if normalized_bet in {"П1", "X", "П2"} and margin > MAX_MARKET_MARGIN_1X2:
                    return
                if normalized_bet.startswith("ТБ") or normalized_bet.startswith("ТМ"):
                    if margin > MAX_MARKET_MARGIN_TOTALS:
                        return
            except Exception:
                pass

        # Quality gate: longshots в текущей модели слишком шумные.
        if normalized_bet == "X" and odd_value > MAX_ODD_DRAW:
            return

        if normalized_bet in {"П1", "П2"} and odd_value > MAX_ODD_1X2:
            return

        if raw_model_prob <= 0 or raw_model_prob >= 1:
            return

        calibrated_prob = _calibrate(raw_model_prob, bet_type, league_code)
        shrunk_prob = _clamp_prob(
            bayesian_shrinkage(
                calibrated_prob,
                market_prob,
                confidence_weight=dyn_weight,
            )
        )
        edge = float(calculate_edge(shrunk_prob, odd_value))

        if edge * 100 >= min_edge_pct and _is_edge_allowed(bet_type, odd_value, edge):
            item = _build_value(
                bet_type=bet_type,
                odd_value=odd_value,
                raw_model_prob=raw_model_prob,
                calibrated_prob=calibrated_prob,
                market_prob=market_prob,
                shrunk_prob=shrunk_prob,
                edge=edge,
                market_margin_pct=market_margin_pct,
            )
            if item:
                values.append(item)

    # 1X2
    outcomes = [
        ("home_win", "П1", "prob_1", "market_prob_h"),
        ("draw", "X", "prob_x", "market_prob_x"),
        ("away_win", "П2", "prob_2", "market_prob_a"),
    ]

    for odd_key, bet_name, prob_col, mkt_prob_key in outcomes:
        if prob_col not in match_data or odd_key not in bk_odds:
            continue

        odd_value = _safe_float(bk_odds.get(odd_key), 0.0)
        raw_model_prob = _safe_float(match_data.get(prob_col), 0.0) / 100.0
        market_prob = float(market_data[mkt_prob_key])

        _add_candidate(
            bet_type=bet_name,
            odd_value=odd_value,
            raw_model_prob=raw_model_prob,
            market_prob=market_prob,
            market_margin_pct=float(market_data.get("margin_pct", 0.0)),
        )

    # Double chance оставляем, если когда-нибудь появятся ключи в odds_data.
    if "double_chance_1x" in bk_odds and "prob_1" in match_data and "prob_x" in match_data:
        odd_value = _safe_float(bk_odds.get("double_chance_1x"), 0.0)
        raw_model_prob = (_safe_float(match_data.get("prob_1")) + _safe_float(match_data.get("prob_x"))) / 100.0
        market_prob = 1.0 / odd_value if odd_value > 1 else 0.0
        _add_candidate("1X", odd_value, raw_model_prob, market_prob, None)

    if "double_chance_x2" in bk_odds and "prob_x" in match_data and "prob_2" in match_data:
        odd_value = _safe_float(bk_odds.get("double_chance_x2"), 0.0)
        raw_model_prob = (_safe_float(match_data.get("prob_x")) + _safe_float(match_data.get("prob_2"))) / 100.0
        market_prob = 1.0 / odd_value if odd_value > 1 else 0.0
        _add_candidate("X2", odd_value, raw_model_prob, market_prob, None)

    if "double_chance_12" in bk_odds and "prob_1" in match_data and "prob_2" in match_data:
        odd_value = _safe_float(bk_odds.get("double_chance_12"), 0.0)
        raw_model_prob = (_safe_float(match_data.get("prob_1")) + _safe_float(match_data.get("prob_2"))) / 100.0
        market_prob = 1.0 / odd_value if odd_value > 1 else 0.0
        _add_candidate("12", odd_value, raw_model_prob, market_prob, None)

    # ТБ/ТМ 2.5 — теперь через no-vig binary margin.
    if "over_25" in match_data:
        over_odd = _safe_float(bk_odds.get("total_over_2_5"), 0.0)
        under_odd = _safe_float(bk_odds.get("total_under_2_5"), 0.0)

        if over_odd > 1 and under_odd > 1:
            over_prob, total_margin = _market_prob_binary(bk_odds, "total_over_2_5", "total_under_2_5")
            if over_prob is not None:
                raw_model_prob = _safe_float(match_data.get("over_25"), 0.0) / 100.0
                _add_candidate("ТБ 2.5", over_odd, raw_model_prob, over_prob, total_margin)

            under_no_vig = remove_binary_margin(under_odd, over_odd)
            if under_no_vig:
                raw_model_prob = (100.0 - _safe_float(match_data.get("over_25"), 0.0)) / 100.0
                _add_candidate(
                    "ТМ 2.5",
                    under_odd,
                    raw_model_prob,
                    float(under_no_vig["market_prob_a"]),
                    float(under_no_vig["margin_pct"]),
                )

    values.sort(key=lambda x: x["edge"], reverse=True)
    return values
