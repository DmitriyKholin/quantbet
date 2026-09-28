"""
services/video/topics.py — Источники тем для видео-фабрики, РЕЖИМ A ("от данных").

Тонкая обёртка над боевой value-логикой (та же цепочка, что /bets/value):
  get_cached_predictions() -> фильтр лиг/окна -> get_value_bets() -> сорт по edge.

НИКАКОЙ новой value-математики: используем ровно то, что видит пользователь на сайте.
READ-ONLY. Отдаёт готовые "уникальные цифры" для LLM-промпта и анимации.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
from sqlalchemy import func, and_
from sqlalchemy.orm import Session

from src.analysis.ml_model import get_cached_predictions
from src.services.decision_service import get_value_bets
from src.utils.time_utils import utc_now
from src.utils.logger import logger
from src.db.models import Match, League

# Идентично роутеру bets.py — единый источник правды по разрешённым лигам.
ALLOWED_LEAGUES = ["WC", "PL", "PD", "SA", "BL1", "FL1", "CL", "ELC", "DED", "BSA", "PPL", "EC"]


def _allowed_match_ids(db: Session) -> set[int]:
    """Матчи разрешённых лиг из боевого источника (тот же фильтр, что на сайте)."""
    return {
        int(row[0]) for row in db.query(Match.id)
        .join(League, Match.league_id == League.id)
        .filter(
            Match.source == "football-data.org",
            League.code.in_(ALLOWED_LEAGUES),
        ).all()
    }


def _collect_value_bets(
    db: Session,
    days_ahead: int,
    min_edge: float,
) -> list[dict]:
    """
    Повторяет логику /bets/value 1:1:
      кэш предиктов -> фильтр лиг + окно времени -> get_value_bets -> сорт по edge.
    Возвращает плоский список value-ставок (готовые цифры).
    """
    raw_preds = get_cached_predictions()
    if not raw_preds:
        logger.warning("⚠️ video/topics: линия предиктов пуста (кэш+live).")
        return []

    allowed_ids = _allowed_match_ids(db)

    now = pd.Timestamp(utc_now())
    max_date = now + pd.Timedelta(days=days_ahead)
    valid_preds: list[dict] = []

    for p in raw_preds:
        match_id = p.get("match_id")
        if match_id is None or int(match_id) not in allowed_ids:
            continue
        try:
            match_dt = pd.Timestamp(p["match_date"])
        except Exception:
            continue
        if (now - pd.Timedelta(hours=2)) <= match_dt <= max_date:
            item = dict(p)
            item["match_date"] = match_dt.to_pydatetime()
            valid_preds.append(item)

    current_utc = utc_now()
    values: list[dict] = []
    for row in valid_preds:
        values.extend(get_value_bets(row, current_utc, min_edge_pct=min_edge))

    values.sort(key=lambda x: (x["edge"], x["match_date"] or utc_now()), reverse=True)
    return values


def _pick_field(bet: dict) -> dict:
    """
    Отбираем ТОЛЬКО безопасные для публикации/промпта поля (без служебных внутренностей).
    Это те самые УТП-цифры, что идут в LLM и в анимацию.
    """
    return {
        "match_id": bet.get("match_id"),
        "match_name": bet.get("match_name"),
        "league_name": bet.get("league_name"),
        "league_code": bet.get("league_code"),
        "match_date": bet.get("match_date").isoformat() if bet.get("match_date") else None,
        "market_type": bet.get("market_type"),
        "selection_name": bet.get("selection_name"),
        "available_odd": round(float(bet["available_odd"]), 2) if bet.get("available_odd") is not None else None,
        # Наша вероятность (финальная, откалиброванная+shrink) в процентах — главная "уникальная цифра".
        "our_prob_pct": round(float(bet["final_prob"]) * 100, 1) if bet.get("final_prob") is not None else None,
        # ВНИМАНИЕ: get_value_bets отдаёт edge как ДОЛЮ (0.0389 = 3.89%). В проценты -> *100.
        "edge_pct": round(float(bet["edge"]) * 100, 1) if bet.get("edge") is not None else None,
    }


def fetch_top_value_matches(
    db: Session,
    limit: int = 3,
    days_ahead: int = 3,
    min_edge: float = 3.0,
) -> dict:
    """
    РЕЖИМ A, главный: тема "Топ-N прогноза дня".
    Возвращает структуру темы для script_gen (Фаза 2).

    Дедупликация по матчу: один матч = одна лучшая (по edge) ставка,
    чтобы Топ-3 были про 3 РАЗНЫХ матча, а не 3 рынка одного матча.
    """
    all_values = _collect_value_bets(db, days_ahead=days_ahead, min_edge=min_edge)

    best_per_match: dict[int, dict] = {}
    for b in all_values:  # уже отсортированы по edge desc — первый = лучший
        mid = b.get("match_id")
        if mid is None:
            continue
        if mid not in best_per_match:
            best_per_match[mid] = b

    picks = list(best_per_match.values())[:limit]

    return {
        "topic_type": "top_value_daily",
        "mode": "A",
        "generated_at": utc_now().isoformat(),
        "count": len(picks),
        "items": [_pick_field(b) for b in picks],
    }


def fetch_week_results(
    db: Session,
    days: int = 7,
    min_sample: int = 5,
    fallback_limit: int = 15,
) -> dict:
    """
    РЕЖИМ A: тема "Итоги недели по точности".

    Источник истины — bet_decisions (реально РАССЧИТАННЫЕ ставки):
      status='settled' AND result_hit IS NOT NULL AND action='ALLOW'.
    action='ALLOW' — только то, что риск-менеджер разрешил (BLOCK_LIMIT исключаем).

    Метрики (все проверяемы из БД, ничего не выдумываем):
      total       — сколько рекомендованных ставок рассчитано за окно
      hits        — сколько зашло (SUM result_hit)
      winrate_pct — hits / total * 100
      roi_pct     — SUM(pnl)/SUM(stake_amount)*100 по строкам с обоими полями (иначе None)
      avg_edge_pct— средний заявленный edge (доля -> %)
      best        — лучший зашедший пик недели (для "геройской" подписи)
      enough      — хватает ли выборки (total >= min_sample)

    Если за окно мало ставок (enough=False) — script_gen (Фаза 2) сам решает:
    публиковать "итоги" на fallback-выборке или заменить формат. Не подгоняем.
    READ-ONLY.
    """
    from datetime import timezone
    from src.db.models import BetDecision

    cutoff = utc_now() - timedelta(days=days)

    base_filter = and_(
        BetDecision.status == "settled",
        BetDecision.action == "ALLOW",
        BetDecision.result_hit.isnot(None),
    )

    # Основное окно недели по дате расчёта.
    window_rows = (
        db.query(BetDecision)
        .filter(base_filter, BetDecision.settled_at >= cutoff)
        .order_by(BetDecision.settled_at.desc())
        .all()
    )

    enough = len(window_rows) >= min_sample

    # Фолбэк: если за окно мало — берём последние N рассчитанных (для наполнения ролика),
    # но честно помечаем enough=False, чтобы наверху знали.
    rows = window_rows
    is_fallback = False
    if not enough:
        rows = (
            db.query(BetDecision)
            .filter(base_filter)
            .order_by(BetDecision.settled_at.desc().nullslast())
            .limit(fallback_limit)
            .all()
        )
        is_fallback = True

    total = len(rows)
    if total == 0:
        logger.info("video/topics.fetch_week_results: нет рассчитанных ставок (окно+фолбэк пусты).")
        return {
            "topic_type": "week_results",
            "mode": "A",
            "generated_at": utc_now().isoformat(),
            "count": 0,
            "items": [],
            "enough": False,
            "_note": "no_settled_bets",
        }

    hits = sum(1 for r in rows if r.result_hit == 1)
    winrate_pct = round(hits / total * 100, 1)

    # ROI только по строкам, где есть и pnl, и stake_amount (>0). Не делим на ноль.
    pnl_sum = 0.0
    stake_sum = 0.0
    for r in rows:
        if r.pnl is not None and r.stake_amount is not None and r.stake_amount > 0:
            pnl_sum += float(r.pnl)
            stake_sum += float(r.stake_amount)
    roi_pct = round(pnl_sum / stake_sum * 100, 1) if stake_sum > 0 else None

    edges = [float(r.edge_calculated) for r in rows if r.edge_calculated is not None]
    avg_edge_pct = round(sum(edges) / len(edges) * 100, 1) if edges else None

    # Лучший зашедший пик недели: hit=1, максимальный коэффициент (эффектнее для ролика).
    winners = [r for r in rows if r.result_hit == 1 and r.available_odd is not None]
    best_obj = None
    if winners:
        top = max(winners, key=lambda r: float(r.available_odd))
        m = db.query(Match).filter(Match.id == top.match_id).first()
        best_obj = {
            "match_id": top.match_id,
            "bet_type": top.bet_type,
            "market_type": top.market_type,
            "selection_name": top.selection_name,
            "available_odd": round(float(top.available_odd), 2),
            "our_prob_pct": round(float(top.model_prob) * 100, 1) if top.model_prob is not None else None,
            "edge_pct": round(float(top.edge_calculated) * 100, 1) if top.edge_calculated is not None else None,
            "match_date": m.date.isoformat() if (m and m.date) else None,
        }

    return {
        "topic_type": "week_results",
        "mode": "A",
        "generated_at": utc_now().isoformat(),
        # title верхнего уровня: остальные источники его отдают, и без него
        # карточка ролика в админке оставалась безымянной, а плейсхолдер
        # {topic} в хуке — незаполненным.
        "title": f"Итоги недели: {winrate_pct}% попаданий из {total}",
        "count": total,
        "window_days": days,
        "enough": enough,
        "is_fallback": is_fallback,
        "summary": {
            "total": total,
            "hits": hits,
            "winrate_pct": winrate_pct,
            "roi_pct": roi_pct,
            "avg_edge_pct": avg_edge_pct,
        },
        "best": best_obj,
        # items оставляем компактным списком для гибкости в script_gen (без служебщины).
        "items": [
            {
                "match_id": r.match_id,
                "bet_type": r.bet_type,
                "selection_name": r.selection_name,
                "available_odd": round(float(r.available_odd), 2) if r.available_odd is not None else None,
                "result_hit": int(r.result_hit) if r.result_hit is not None else None,
                "our_prob_pct": round(float(r.model_prob) * 100, 1) if r.model_prob is not None else None,
                "edge_pct": round(float(r.edge_calculated) * 100, 1) if r.edge_calculated is not None else None,
            }
            for r in rows
        ],
    }

def fetch_match_reaction(
    db: Session,
    lookback_days: int = 14,
    prefer_hit: bool = True,
) -> dict:
    """
    РЕЖИМ A: тема "Реакция на матч".

    Завершённый матч, по которому у нас БЫЛ прогноз, + РЕАЛЬНЫЙ результат (счёт).
    Источник истины — bet_decisions (settled, ALLOW, result_hit IS NOT NULL) + Match (счёт).
    Даёт flash полную связку "прогноз -> что произошло" (без неё reaction пустой).

    prefer_hit=True: предпочесть ЗАШЕДШИЙ прогноз (драматургия "мы говорили — так и вышло").
    Если зашедших нет — берём свежайший завершённый (промах обыграем честно).
    READ-ONLY. По образцу fetch_week_results.
    """
    from datetime import timezone
    from src.db.models import BetDecision

    cutoff = utc_now() - timedelta(days=lookback_days)

    base_filter = and_(
        BetDecision.status == "settled",
        BetDecision.action == "ALLOW",
        BetDecision.result_hit.isnot(None),
        BetDecision.settled_at >= cutoff,
    )

    rows = (
        db.query(BetDecision)
        .filter(base_filter)
        .order_by(BetDecision.settled_at.desc())
        .all()
    )

    if not rows:
        logger.info("video/topics.fetch_match_reaction: нет завершённых прогнозов за окно.")
        return {
            "topic_type": "match_reaction",
            "mode": "A",
            "generated_at": utc_now().isoformat(),
            "count": 0,
            "items": [],
            "_note": "no_settled_bets",
        }

    # выбор матча: сначала зашедший (эффектнее), иначе — самый свежий
    chosen = None
    if prefer_hit:
        chosen = next((r for r in rows if r.result_hit == 1), None)
    if chosen is None:
        chosen = rows[0]

    m = db.query(Match).filter(Match.id == chosen.match_id).first()
    home = m.home_team.name if (m and m.home_team) else None
    away = m.away_team.name if (m and m.away_team) else None

    # Лига — как в _pick_field для остальных форматов. Без неё caption не мог
    # поставить хэштег реальной лиги, и в теги уезжала чужая (job 37: матч
    # Ligue 1 с тегом #премьерлига). Отдельным запросом, а не через
    # relationship: имя связи в модели Match не гарантировано.
    league_name = league_code = None
    if m is not None and getattr(m, "league_id", None):
        lg = db.query(League).filter(League.id == m.league_id).first()
        if lg is not None:
            league_name = lg.name
            league_code = lg.code
    match_name = f"{home} — {away}" if (home and away) else (m.id if m else "матч")

    item = {
        "match_id": chosen.match_id,
        "match_name": match_name,
        "league_name": league_name,
        "league_code": league_code,
        "home_team": home,
        "away_team": away,
        "home_score": m.home_score if m else None,
        "away_score": m.away_score if m else None,
        "match_date": m.date.isoformat() if (m and m.date) else None,
        "market_type": chosen.market_type,
        "selection_name": chosen.selection_name,
        "available_odd": round(float(chosen.available_odd), 2) if chosen.available_odd is not None else None,
        "our_prob_pct": round(float(chosen.model_prob) * 100, 1) if chosen.model_prob is not None else None,
        "edge_pct": round(float(chosen.edge_calculated) * 100, 1) if chosen.edge_calculated is not None else None,
        "result_hit": int(chosen.result_hit) if chosen.result_hit is not None else None,
    }

    return {
        "topic_type": "match_reaction",
        "mode": "A",
        "generated_at": utc_now().isoformat(),
        "count": 1,
        "items": [item],
    }

