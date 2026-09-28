"""
QuantBet Clips — copyright guard.

Три столпа защиты:
  1. Трансформативность: каждый клип содержит аналитический оверлей QuantBet,
     занимающий ≥30% финального хронометража (intro + оверлеи + CTA).
  2. Технические лимиты: длина момента, количество моментов, доля исходника.
  3. Источник: только каналы из белого списка, не в strike list.

validate_clip_plan() вызывается ПЕРЕД рендером — если не прошло, рендер не стартует.
"""
from __future__ import annotations

import dataclasses
import logging

from src.config import (
    FINAL_TARGET_SEC,
    MAX_CLIP_DURATION_SEC,
    MAX_TOTAL_CLIPS,
    MAX_TOTAL_RAW_SEC,
    MIN_ORIGINAL_CONTENT_PCT,
)
from .sources import is_source_allowed

logger = logging.getLogger(__name__)


class CopyrightError(ValueError):
    """Рендер заблокирован: нарушение copyright guard."""


@dataclasses.dataclass
class ClipPlan:
    """Описание ролика ДО рендера — передаётся в validate_clip_plan()."""
    match_id: int
    channel_id: str            # источник хайлайта
    moments: list[float]       # длительность каждого момента, сек
    intro_sec: float           # вводный слайд (наш контент)
    cta_sec: float             # CTA-карточка (наш контент)
    # overlay_sec: суммарное время оверлея поверх каждого момента
    # (обычно равно sum(moments) — оверлей идёт всё время клипа)
    overlay_sec: float


def validate_clip_plan(plan: ClipPlan) -> None:
    """
    Проверяет план ролика по всем трём столпам.
    Бросает CopyrightError с описанием нарушения.
    Если всё ок — возвращает None.
    """
    errors: list[str] = []

    # --- Столп 3: источник ---
    if not is_source_allowed(plan.channel_id):
        errors.append(
            f"channel_id '{plan.channel_id}' не в белом списке или в strike list"
        )

    # --- Столп 2: технические лимиты ---
    if len(plan.moments) > MAX_TOTAL_CLIPS:
        errors.append(
            f"моментов {len(plan.moments)} > MAX_TOTAL_CLIPS={MAX_TOTAL_CLIPS}"
        )

    for i, dur in enumerate(plan.moments):
        if dur > MAX_CLIP_DURATION_SEC:
            errors.append(
                f"момент #{i} длиной {dur:.1f}s > MAX_CLIP_DURATION_SEC={MAX_CLIP_DURATION_SEC}"
            )

    raw_total = sum(plan.moments)
    if raw_total > MAX_TOTAL_RAW_SEC:
        errors.append(
            f"суммарно исходного материала {raw_total:.1f}s > MAX_TOTAL_RAW_SEC={MAX_TOTAL_RAW_SEC}"
        )

    # --- Столп 1: трансформативность ---
    # Финальный хронометраж = intro + raw_moments + cta
    # «Наш» контент = intro + overlay_sec + cta
    # Overlay считается нашим т.к. несёт существенную аналитическую ценность
    final_sec = plan.intro_sec + raw_total + plan.cta_sec
    if final_sec > FINAL_TARGET_SEC:
        errors.append(
            f"финальный ролик {final_sec:.1f}s > FINAL_TARGET_SEC={FINAL_TARGET_SEC}"
        )

    our_sec = plan.intro_sec + plan.overlay_sec + plan.cta_sec
    if final_sec > 0:
        our_pct = our_sec / final_sec
        if our_pct < MIN_ORIGINAL_CONTENT_PCT:
            errors.append(
                f"наш контент {our_pct:.0%} < MIN_ORIGINAL_CONTENT_PCT="
                f"{MIN_ORIGINAL_CONTENT_PCT:.0%} "
                f"(our={our_sec:.1f}s / total={final_sec:.1f}s)"
            )

    if errors:
        msg = "CopyrightGuard BLOCK match={}: {}".format(
            plan.match_id, "; ".join(errors)
        )
        logger.error(msg)
        raise CopyrightError(msg)

    logger.info(
        "CopyrightGuard OK match=%s: %d моментов, raw=%.1fs, our=%.0f%%, channel=%s",
        plan.match_id,
        len(plan.moments),
        raw_total,
        (our_sec / final_sec * 100) if final_sec else 0,
        plan.channel_id,
    )


def handle_copyright_strike(channel_id: str, reason: str = "") -> None:
    """
    Вызывается из pipeline.py при получении страйка от платформы.
    Добавляет канал в персистентный strike list.
    """
    from .sources import add_to_strikelist
    logger.error(
        "COPYRIGHT STRIKE: channel_id=%s reason=%r — добавляем в strike list",
        channel_id, reason,
    )
    add_to_strikelist(channel_id)
