"""
QuantBet Clips — scorer: отбор топ-N моментов из списка ScoredMoment.

Принимает сырой список от Detector, применяет весовую модель (EVENT_WEIGHTS
+ позиционные бонусы/штрафы), проверяет copyright-лимиты и возвращает
отсортированный топ-N в хронологическом порядке.

Отдельный модуль нужен чтобы логику отбора можно было переиспользовать
без PySceneDetect (например, при ручном задании таймкодов в pipeline).
"""
from __future__ import annotations

import dataclasses
import json
import logging
from pathlib import Path
from typing import Optional

from src.config import MAX_CLIP_DURATION_SEC, MAX_TOTAL_CLIPS, MAX_TOTAL_RAW_SEC
from .detector import ScoredMoment

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Веса событий (0..1)
# ---------------------------------------------------------------------------
EVENT_WEIGHTS: dict[str, float] = {
    "goal":      1.00,
    "penalty":   0.90,
    "var":       0.80,
    "red_card":  0.75,
    "save":      0.55,
    "near_miss": 0.40,
    "scene":     0.10,  # сцена без распознанного события
}

# Позиционные бонусы/штрафы (добавляются к EVENT_WEIGHTS * базовый score)
_BONUS_LATE_GAME    = +0.10   # сцена в последних 15% ролика — финальный напряг
_BONUS_IDEAL_DUR    = +0.05   # длительность 8-20 сек — идеальный момент
_PENALTY_TOO_SHORT  = -0.20   # < 3 сек — переходная сцена
_PENALTY_TOO_LONG   = -0.30   # > MAX_CLIP_DURATION_SEC — под лимит не влезет

_IDEAL_DUR_MIN = 8.0
_IDEAL_DUR_MAX = 20.0
_LATE_GAME_PCT = 0.85   # последние 15% видео


# ---------------------------------------------------------------------------
# MatchAnalytics: данные для оверлея (заполняется из latest_predictions.json)
# ---------------------------------------------------------------------------
@dataclasses.dataclass
class MatchAnalytics:
    """Аналитические данные матча для оверлея и caption."""
    match_id: int
    home_team: str
    away_team: str
    league_code: str
    league_name: str
    match_date: str           # ISO-8601
    prob_1: float             # П1, %
    prob_x: float             # Х, %
    prob_2: float             # П2, %
    home_xg: float
    away_xg: float
    home_score: Optional[int] = None   # заполняется после матча из БД
    away_score: Optional[int] = None


def load_match_analytics(match_id: int) -> Optional[MatchAnalytics]:
    """
    Загружает аналитику матча из /app/models/latest_predictions.json.
    Возвращает None если match_id не найден.
    """
    pred_path = Path("/app/models/latest_predictions.json")
    if not pred_path.exists():
        logger.error("latest_predictions.json not found at %s", pred_path)
        return None

    try:
        data = json.loads(pred_path.read_text())
    except Exception as exc:
        logger.error("Failed to read latest_predictions.json: %s", exc)
        return None

    # формат может быть dict{str(match_id): {...}} или list[{...}]
    if isinstance(data, dict):
        entry = data.get(str(match_id))
    else:
        entries = [e for e in data if e.get("match_id") == match_id]
        entry = entries[0] if entries else None

    if entry is None:
        logger.warning("match_id=%s not found in latest_predictions.json", match_id)
        return None

    return MatchAnalytics(
        match_id=match_id,
        home_team=entry.get("match_name", "").split(" vs ")[0].strip(),
        away_team=entry.get("match_name", "").split(" vs ")[-1].strip(),
        league_code=entry.get("league_code", ""),
        league_name=entry.get("league_name", ""),
        match_date=entry.get("match_date", "")[:10],
        prob_1=float(entry.get("prob_1", 0)),
        prob_x=float(entry.get("prob_x", 0)),
        prob_2=float(entry.get("prob_2", 0)),
        home_xg=float(entry.get("home_xg", 0)),
        away_xg=float(entry.get("away_xg", 0)),
    )


# ---------------------------------------------------------------------------
# Scorer
# ---------------------------------------------------------------------------
class Scorer:
    """
    Применяет весовую модель к списку ScoredMoment и возвращает топ-N.

    Использование:
        moments = Detector().detect(video_path)
        top = Scorer().select(moments, video_duration=480.0, top_n=4)
    """

    def select(
        self,
        moments: list[ScoredMoment],
        video_duration: float,
        top_n: int = MAX_TOTAL_CLIPS,
        max_clip_duration_sec: float = MAX_CLIP_DURATION_SEC,
    ) -> list[ScoredMoment]:
        """
        Отбирает top_n лучших моментов.

        video_duration: полная длина исходного видео (сек) — нужна для
                        расчёта позиционного бонуса late_game.
        Возвращает список в хронологическом порядке (не по score).
        """
        if not moments:
            return []

        # 1. Пересчитываем финальный score с весами и бонусами
        scored = [
            (m, self._final_score(m, video_duration, max_clip_duration_sec))
            for m in moments
        ]

        # 2. Отфильтровываем сцены длиннее лимита — в ролик всё равно не войдут
        scored = [
            (m, s) for m, s in scored
            if m.scene.duration <= max_clip_duration_sec
        ]

        if not scored:
            logger.warning("All moments exceeded max_clip_duration_sec=%s", max_clip_duration_sec)
            return []

        # 3. Сортируем по score DESC
        scored.sort(key=lambda x: x[1], reverse=True)

        # 4. Берём топ-N, но проверяем суммарный хронометраж
        selected: list[ScoredMoment] = []
        total_raw = 0.0

        for moment, score in scored:
            if len(selected) >= top_n:
                break
            if total_raw + moment.scene.duration > MAX_TOTAL_RAW_SEC:
                logger.debug(
                    "Skipping moment %.1fs (total would exceed MAX_TOTAL_RAW_SEC=%.1f)",
                    moment.scene.duration, MAX_TOTAL_RAW_SEC,
                )
                continue
            # обновляем score на финальный
            moment.score = score
            selected.append(moment)
            total_raw += moment.scene.duration

        # 5. Возвращаем в хронологическом порядке
        selected.sort(key=lambda m: m.scene.start_sec)

        logger.info(
            "Scorer: %d candidates → %d selected, total_raw=%.1fs",
            len(moments), len(selected), total_raw,
        )
        return selected

    # ------------------------------------------------------------------

    def _final_score(self, moment: ScoredMoment, video_duration: float, max_clip_duration_sec: float) -> float:
        """Весовая модель: event_weight + позиционные бонусы."""
        base = EVENT_WEIGHTS.get(moment.event_type, EVENT_WEIGHTS["scene"])
        bonus = 0.0

        dur = moment.scene.duration

        # слишком короткая или длинная сцена
        if dur < 3.0:
            bonus += _PENALTY_TOO_SHORT
        elif dur > max_clip_duration_sec:
            bonus += _PENALTY_TOO_LONG
        elif _IDEAL_DUR_MIN <= dur <= _IDEAL_DUR_MAX:
            bonus += _BONUS_IDEAL_DUR

        # финальный отрезок матча
        if video_duration > 0:
            pos = moment.scene.start_sec / video_duration
            if pos >= _LATE_GAME_PCT:
                bonus += _BONUS_LATE_GAME

        return round(base + bonus, 4)

    def summary(self, moments: list[ScoredMoment]) -> str:
        """Читаемый дамп для логов/отладки."""
        lines = []
        for i, m in enumerate(moments, 1):
            lines.append(
                f"  #{i} {m.overlay_hint:15s} "
                f"{m.scene.start_sec:6.1f}–{m.scene.end_sec:6.1f}s "
                f"({m.scene.duration:.1f}s) "
                f"score={m.score:.3f} "
                f'"{m.whisper_text[:40]}"'
            )
        return "\n".join(lines)
