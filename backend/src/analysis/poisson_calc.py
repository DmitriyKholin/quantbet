import pandas as pd
import numpy as np
from scipy.stats import poisson
from src.utils.time_utils import to_naive

# Корреляция Диксона-Коулза для корректировки счетов 0-0, 1-1, 1-0, 0-1
# Чем более "низовая" лига, тем больше модуль rho
LEAGUE_RHO = {
    "default": -0.13,
    "PL": -0.15,   # Англия (АПЛ)
    "PD": -0.12,   # Испания
    "SA": -0.16,   # Италия
    "BL1": -0.10,  # Германия
    "FL1": -0.14   # Франция
}


def _safe_ratio(value: float, baseline: float, default: float = 1.0) -> float:
    if baseline is None or baseline <= 0:
        return default
    return float(value) / float(baseline)


def _sample_weight(n: int, full_n: int = 8) -> float:
    """
    Вес доверия выборке.
    При малой выборке сильнее тянем метрику к 1.0 (среднему уровню лиги).
    """
    if n <= 0:
        return 0.0
    return min(float(n) / float(full_n), 1.0)


def _blend_towards_one(raw_value: float, sample_n: int, full_n: int = 8) -> float:
    w = _sample_weight(sample_n, full_n=full_n)
    return (raw_value * w) + (1.0 * (1.0 - w))


def _build_score_matrix(home_goal_exp: float, away_goal_exp: float, rho: float = -0.13, max_goals: int = 6):
    prob_home_win = 0.0
    prob_draw = 0.0
    prob_away_win = 0.0
    matrix = np.zeros((max_goals, max_goals))

    for i in range(max_goals):
        for j in range(max_goals):
            p = poisson.pmf(i, home_goal_exp) * poisson.pmf(j, away_goal_exp)

            # Dixon-Coles correction
            if (i <= 1) and (j <= 1):
                correction_factor = 1.0
                if i == 0 and j == 0:
                    correction_factor = 1 - (home_goal_exp * away_goal_exp * rho)
                elif i == 0 and j == 1:
                    correction_factor = 1 + (home_goal_exp * away_goal_exp * rho)
                elif i == 1 and j == 0:
                    correction_factor = 1 + (home_goal_exp * away_goal_exp * rho)
                elif i == 1 and j == 1:
                    correction_factor = 1 - (home_goal_exp * away_goal_exp * rho)
                p = max(0.0, p * correction_factor)

            matrix[i][j] = p

            if i > j:
                prob_home_win += p
            elif i == j:
                prob_draw += p
            else:
                prob_away_win += p

    total_prob = prob_home_win + prob_draw + prob_away_win
    if total_prob > 0:
        matrix = matrix / total_prob
        return (
            prob_home_win / total_prob,
            prob_draw / total_prob,
            prob_away_win / total_prob,
            home_goal_exp,
            away_goal_exp,
            matrix.tolist()
        )

    # Совсем аварийный fallback
    matrix = np.zeros((max_goals, max_goals))
    matrix[1][0] = 0.18
    matrix[1][1] = 0.16
    matrix[0][1] = 0.13
    matrix[2][1] = 0.12
    matrix[1][2] = 0.11
    matrix[0][0] = 0.12
    matrix[2][0] = 0.09
    matrix[0][2] = 0.09
    matrix = matrix / matrix.sum()

    return 0.44, 0.28, 0.28, home_goal_exp, away_goal_exp, matrix.tolist()


def get_poisson_probabilities(home_goal_exp, away_goal_exp, rho=-0.13):
    """
    Рассчитывает матрицу вероятностей по Диксону-Коулзу.
    Интерфейс сохранен.
    """
    return _build_score_matrix(home_goal_exp, away_goal_exp, rho=rho, max_goals=6)


def calculate_point_in_time_poisson(matches_df, league_code, home_team_id, away_team_id, cutoff_date):
    """
    Time-aware Poisson/xG proxy.
    Интерфейс сохранен без изменений.

    Улучшения:
    - blend общей формы и формы по venue;
    - shrinkage к среднему лиги при малой выборке;
    - более стабильный fallback;
    - снижение переобучения на маленьких выборках.
    """
    cutoff_date = to_naive(cutoff_date)

    history = matches_df[
        (matches_df["date"] < cutoff_date)
    ].copy()

    rho = LEAGUE_RHO.get(league_code, LEAGUE_RHO["default"])

    # Базовый fallback с живой матрицей
    fallback_home_xg = 1.20
    fallback_away_xg = 0.90
    fallback = _build_score_matrix(fallback_home_xg, fallback_away_xg, rho=rho, max_goals=6)

    if history.empty or len(history) < 3:
        return fallback

    avg_home_goals = float(history["home_score"].mean()) if len(history) > 0 else 1.35
    avg_away_goals = float(history["away_score"].mean()) if len(history) > 0 else 1.10

    if avg_home_goals <= 0:
        avg_home_goals = 1.35
    if avg_away_goals <= 0:
        avg_away_goals = 1.10

    # Общая форма команды
    home_team_all = history[
        (history["home_team_id"].astype(str) == str(home_team_id)) |
        (history["away_team_id"].astype(str) == str(home_team_id))
    ].tail(12)

    away_team_all = history[
        (history["home_team_id"].astype(str) == str(away_team_id)) |
        (history["away_team_id"].astype(str) == str(away_team_id))
    ].tail(12)

    # Venue-specific форма
    home_team_home = history[
        history["home_team_id"].astype(str) == str(home_team_id)
    ].tail(8)

    away_team_away = history[
        history["away_team_id"].astype(str) == str(away_team_id)
    ].tail(8)

    if len(home_team_all) < 2 or len(away_team_all) < 2:
        return fallback

    def _team_scored_conceded(df: pd.DataFrame, team_id) -> tuple[float, float]:
        if df.empty:
            return 0.0, 0.0

        scored = []
        conceded = []

        for row in df.itertuples():
            is_home = str(row.home_team_id) == str(team_id)
            s = row.home_score if is_home else row.away_score
            c = row.away_score if is_home else row.home_score
            scored.append(float(s))
            conceded.append(float(c))

        return float(np.mean(scored)), float(np.mean(conceded))

    # Overall
    home_all_scored, home_all_conceded = _team_scored_conceded(home_team_all, home_team_id)
    away_all_scored, away_all_conceded = _team_scored_conceded(away_team_all, away_team_id)

    # Venue-only
    home_home_scored = float(home_team_home["home_score"].mean()) if len(home_team_home) > 0 else home_all_scored
    home_home_conceded = float(home_team_home["away_score"].mean()) if len(home_team_home) > 0 else home_all_conceded

    away_away_scored = float(away_team_away["away_score"].mean()) if len(away_team_away) > 0 else away_all_scored
    away_away_conceded = float(away_team_away["home_score"].mean()) if len(away_team_away) > 0 else away_all_conceded

    # Нормированные силы к среднему по лиге
    home_att_overall = _safe_ratio(home_all_scored, avg_home_goals, 1.0)
    home_def_overall = _safe_ratio(home_all_conceded, avg_away_goals, 1.0)

    away_att_overall = _safe_ratio(away_all_scored, avg_away_goals, 1.0)
    away_def_overall = _safe_ratio(away_all_conceded, avg_home_goals, 1.0)

    home_att_venue = _safe_ratio(home_home_scored, avg_home_goals, 1.0)
    home_def_venue = _safe_ratio(home_home_conceded, avg_away_goals, 1.0)

    away_att_venue = _safe_ratio(away_away_scored, avg_away_goals, 1.0)
    away_def_venue = _safe_ratio(away_away_conceded, avg_home_goals, 1.0)

    # Смешиваем overall и venue.
    # Venue важно, но не должно полностью диктовать модель на маленькой выборке.
    home_att_raw = (0.60 * home_att_overall) + (0.40 * home_att_venue)
    home_def_raw = (0.60 * home_def_overall) + (0.40 * home_def_venue)

    away_att_raw = (0.60 * away_att_overall) + (0.40 * away_att_venue)
    away_def_raw = (0.60 * away_def_overall) + (0.40 * away_def_venue)

    # Shrinkage к 1.0 по размеру выборки
    home_sample_n = min(len(home_team_all), 8)
    away_sample_n = min(len(away_team_all), 8)
    home_venue_n = min(len(home_team_home), 8)
    away_venue_n = min(len(away_team_away), 8)

    # Эффективный размер выборки — смесь общей и venue формы
    home_eff_n = int(round(0.6 * home_sample_n + 0.4 * home_venue_n))
    away_eff_n = int(round(0.6 * away_sample_n + 0.4 * away_venue_n))

    home_att = _blend_towards_one(home_att_raw, home_eff_n, full_n=8)
    home_def = _blend_towards_one(home_def_raw, home_eff_n, full_n=8)

    away_att = _blend_towards_one(away_att_raw, away_eff_n, full_n=8)
    away_def = _blend_towards_one(away_def_raw, away_eff_n, full_n=8)

    # Goal expectations
    home_goal_exp = home_att * away_def * avg_home_goals
    away_goal_exp = away_att * home_def * avg_away_goals

    # Дополнительная стабилизация против экстремальных перекосов
    # особенно в матчах топ-команд на маленьких выборках
    total_xg = home_goal_exp + away_goal_exp
    if total_xg > 4.8:
        scale = 4.8 / total_xg
        home_goal_exp *= scale
        away_goal_exp *= scale

    # Легкий clamp
    home_goal_exp = min(max(float(home_goal_exp), 0.35), 3.20)
    away_goal_exp = min(max(float(away_goal_exp), 0.35), 3.20)

    return get_poisson_probabilities(home_goal_exp, away_goal_exp, rho=rho)