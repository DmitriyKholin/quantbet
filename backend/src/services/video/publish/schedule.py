"""
services/video/publish/schedule.py — слоты публикации (Фаза 8.3c).

ЧИСТЫЙ модуль: без БД и сети. На вход — now, строка слотов и множество
занятых времён; на выход — datetime. Тестируется офлайн.

ПОЧЕМУ СЛОТЫ ВООБЩЕ:
  Без них scheduled_at=NULL -> поллер публикует в течение 5 минут после
  одобрения. Одобрил три ролика в 03:00 — три ночных поста подряд.
  Обе платформы читают это как спам, а ночной постинг убивает охват.

ВРЕМЯ ВЕЗДЕ UTC. BackgroundScheduler в проекте запущен без timezone,
и в scheduler.py это прямо задокументировано у video_cleanup_daily.
PUBLISH_SLOTS="07:00,12:00,17:00" UTC = 10:00/15:00/20:00 МСК.

РАЗНОС ПЛАТФОРМ: публикация на YouTube и Instagram в одну и ту же секунду —
машинный след. Даём Instagram +7 минут. Число некруглое намеренно.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

logger = logging.getLogger(__name__)

# Если PUBLISH_SLOTS не распарсился — НЕ публикуем немедленно (это худший
# из вариантов), а падаем на безопасное расписание по умолчанию.
_FALLBACK_SLOTS = ("07:00", "12:00", "17:00")

# Смещение по платформам, минуты.
PLATFORM_OFFSET_MIN = {"youtube": 0, "instagram": 7}

# Насколько далеко вперёд ищем свободный слот. 7 суток * 3 слота = 21
# попытка; если и там занято — очередь переполнена, это уже аномалия.
_HORIZON_DAYS = 7


def parse_slots(raw: Optional[str]) -> list:
    """
    "07:00,12:00,17:00" -> [(7,0), (12,0), (17,0)], отсортировано, без дублей.
    Мусорные записи пропускаются с warning. Пустой результат -> fallback.
    """
    out = []
    for chunk in (raw or "").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            hh, mm = chunk.split(":")
            h, m = int(hh), int(mm)
            if not (0 <= h <= 23 and 0 <= m <= 59):
                raise ValueError(f"вне диапазона: {chunk!r}")
            out.append((h, m))
        except (ValueError, TypeError) as e:
            logger.warning("schedule: слот %r пропущен (%s)", chunk, e)
    if not out:
        logger.warning("schedule: PUBLISH_SLOTS=%r не распарсился -> fallback %s",
                       raw, _FALLBACK_SLOTS)
        return parse_slots(",".join(_FALLBACK_SLOTS))
    return sorted(set(out))


def _slot_times(now: datetime, slots: list) -> Iterable[datetime]:
    """Генератор будущих слотов начиная с now, по возрастанию."""
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    for d in range(_HORIZON_DAYS + 1):
        base = day + timedelta(days=d)
        for h, m in slots:
            t = base.replace(hour=h, minute=m)
            if t > now:
                yield t


def next_slot(
    now: datetime,
    raw_slots: Optional[str],
    *,
    platform: str = "",
    taken: Optional[Iterable[datetime]] = None,
) -> datetime:
    """
    Ближайший свободный слот для платформы (UTC, tz-aware).

    taken — уже занятые этой платформой времена. Слот считается занятым,
    если разница меньше 60 секунд: сравнивать datetime на равенство
    ненадёжно (микросекунды из БД).

    Никогда не возвращает None: если за горизонт не уложились, отдаём
    последний кандидат. Пустой scheduled_at = публикация немедленно,
    а это ровно то, от чего мы защищаемся.
    """
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    slots = parse_slots(raw_slots)
    offset = timedelta(minutes=PLATFORM_OFFSET_MIN.get((platform or "").lower(), 0))

    busy = []
    for t in (taken or ()):
        if t is None:
            continue
        busy.append(t if t.tzinfo else t.replace(tzinfo=timezone.utc))

    last = None
    for base in _slot_times(now, slots):
        cand = base + offset
        if cand <= now:
            continue
        last = cand
        if not any(abs((cand - b).total_seconds()) < 60 for b in busy):
            return cand

    logger.warning("schedule: свободный слот не найден за %s дней "
                   "(platform=%s, занято=%s) -> отдаю %s",
                   _HORIZON_DAYS, platform, len(busy), last)
    return last or (now + timedelta(hours=1))
