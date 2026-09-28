"""
services/video/topic_router.py — единая точка маршрутизации «формат -> тема».

ПЕРЕРАБОТКА 28.08.2026. Маршрутизация шла по topic_type из formats.py, и
  два формата (facts, quote) указывали на ОДИН источник — беттинг-банк, где
  35 тем из 40 были про ставки. Reaction ходил в bet_decisions и делал ролик
  про нас, а не про матч. Отсюда диагноз: «какую тематику ни выбери, всё
  сводится к коэффициентам и нашему сервису».

  Теперь источник берётся из content_policy.POLICIES[fmt]['sources'] —
  там же, где лежат персона, запреты и правило концовки. Один источник
  правды: добавляя формат, нельзя забыть прописать ему источник, потому
  что политика без него не проходит самопроверку.

НЕСКОЛЬКО ИСТОЧНИКОВ НА ФОРМАТ — ЭТО НОРМА:
  facts     -> bank:football (основа, 78 тем) + rss:knowledge (свежий факт)
  news_take -> rss:news + rss:gossip (слухи — лучшее сырьё для сарказма)
  Порядок в кортеже задаёт приоритет, но выбор ВЗВЕШЕННЫЙ: если всегда
  брать первый, второй источник не увидит зритель. Пропорции ниже.

ЧЕСТНО ОБ ОГРАНИЧЕНИЯХ ИСТОЧНИКОВ (замеры 28.08.2026):
  rss:match_report — 3-4 записи в неделю, только АПЛ (Guardian закрыл
    отдельный фид отчётов; счёт в заголовке выносит лишь этот источник).
    В паузы на сборные категория ПУСТА, и reaction честно скажет «нет
    данных» вместо ролика-разбора жеребьёвки.
  rss:knowledge — рубрика выходит примерно раз в неделю, 20 записей в
    ленте. Поэтому она добавка к банку, а не замена ему.

READ-ONLY по данным. Никогда не бросает наружу: пустой источник — штатная
ситуация (нет матчей, фид недоступен), а не повод ронять запрос.
"""
from __future__ import annotations

import logging
import random
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from src.services.video import topics as topics_mod
from src.services.video import bank_football, bank_quotes
from src.services.video.formats import FORMATS, get_format, list_formats
from src.services.video.content_policy import (
    get_policy, SOURCE_DB, SOURCE_RSS_NEWS, SOURCE_RSS_GOSSIP,
    SOURCE_RSS_MATCH_REPORT, SOURCE_RSS_KNOWLEDGE,
    SOURCE_BANK_FOOTBALL, SOURCE_BANK_QUOTES,
)

logger = logging.getLogger(__name__)

# Порог value-темы. 2.5% — компромисс: ниже начинается шум калибровки,
# выше — темы кончаются в дни без матчей.
_MIN_EDGE_PCT = 2.5
_DAYS_AHEAD = 4

# Ниже этого winrate формат «Итоги недели» не публикуется (см. build_topic).
_MIN_WINRATE_PCT = 40.0

# Вес источника при выборе. Свежий инфоповод ценнее банка (он про сегодня),
# но банк надёжнее (никогда не пуст). Слухи реже новостей: их всего ~24 в
# ленте, и они однотипны — на них легко скатиться в один жанр.
_SOURCE_WEIGHT = {
    SOURCE_BANK_FOOTBALL: 4,
    SOURCE_RSS_KNOWLEDGE: 3,
    SOURCE_RSS_NEWS: 4,
    SOURCE_RSS_GOSSIP: 2,
    SOURCE_BANK_QUOTES: 1,
    SOURCE_RSS_MATCH_REPORT: 1,
    SOURCE_DB: 1,
}


def _fetch_from_source(db: Session, source: str, format_key: str) -> Tuple[Optional[dict], Optional[str]]:
    """
    Тема из ОДНОГО источника. Возвращает (topic, error) — ровно одно не None.
    Импорты RSS локальные: модуль ходит в сеть, а topic_router грузится на
    каждом тике поллера, в том числе когда RSS-форматы не нужны.
    """
    if source == SOURCE_DB:
        if format_key == "results":
            t = topics_mod.fetch_week_results(db)
            if not t.get("items"):
                return None, "нет рассчитанных ставок за период"
            # ЗАЩИТА БРЕНДА. Формат «Итоги недели» — витрина сервиса, и на
            # автопилоте он уходит в публикацию без человека. Замер
            # 28.08.2026 дал winrate 17.1% из 41: ролик «наши прогнозы
            # заходят в 17% случаев» — прямая антиреклама, как бы ни была
            # математически объяснима цифра при высоких коэффициентах.
            # Ниже порога слот честно пропускается.
            wr = ((t.get("summary") or {}).get("winrate_pct"))
            if wr is not None and float(wr) < _MIN_WINRATE_PCT:
                return None, (
                    f"winrate {wr}% ниже порога публикации {_MIN_WINRATE_PCT}% "
                    f"— ролик-итоги навредил бы репутации"
                )
            return t, None
        limit = 3 if format_key == "top3" else 1
        t = topics_mod.fetch_top_value_matches(
            db, limit=limit, days_ahead=_DAYS_AHEAD, min_edge=_MIN_EDGE_PCT
        )
        if not t.get("items"):
            return None, f"нет value-ставок с edge >= {_MIN_EDGE_PCT}%"
        return t, None

    if source == SOURCE_BANK_FOOTBALL:
        t = bank_football.fetch_football_topic(limit=1)
        if not t.get("items"):
            return None, "банк футбольных тем пуст"
        return t, None

    if source == SOURCE_BANK_QUOTES:
        t = bank_quotes.fetch_quote_topic(limit=1)
        if not t.get("items"):
            return None, "банк цитат пуст"
        return t, None

    if source.startswith("rss:"):
        from src.services.video import rss_sources

        category = source.split(":", 1)[1]
        t = rss_sources.fetch_topic(category, limit=1)
        if not t.get("items"):
            return None, f"нет свежих материалов в RSS-категории '{category}'"
        return t, None

    return None, f"неизвестный источник '{source}'"


def _ordered_sources(sources: tuple, rng: random.Random) -> list:
    """
    Источники в порядке попытки: взвешенная перетасовка.
    Первый в кортеже не должен вытеснять остальные — иначе rss:knowledge
    для facts не увидит никто, и лента снова станет однообразной.
    """
    pool = list(sources)
    out: list = []
    while pool:
        bag: list = []
        for s in pool:
            bag.extend([s] * max(1, _SOURCE_WEIGHT.get(s, 1)))
        chosen = rng.choice(bag)
        out.append(chosen)
        pool = [s for s in pool if s != chosen]
    return out


def build_topic(
    db: Session,
    format_key: str,
    rng: Optional[random.Random] = None,
) -> Tuple[Optional[dict], Optional[str]]:
    """
    Тема под формат. Возвращает (topic, error) — ровно одно из двух не None.

    Перебирает источники формата (взвешенно) и берёт первый с данными.
    Если пусты все — возвращает сводную причину по каждому: в админке
    должно быть видно, ЧТО именно не сработало, а не «нет данных».
    """
    r = rng or random
    try:
        get_format(format_key)
        policy = get_policy(format_key)
    except KeyError as e:
        return None, str(e)

    reasons: list = []
    for source in _ordered_sources(policy["sources"], r):
        try:
            topic, err = _fetch_from_source(db, source, format_key)
        except Exception as e:  # noqa: BLE001 — сбой источника не роняет запрос
            logger.exception("topic_router: источник '%s' упал (%s): %s",
                             source, format_key, e)
            reasons.append(f"{source}: {e}")
            continue
        if topic is not None:
            topic["_source"] = source        # след для админки и отладки
            return topic, None
        reasons.append(f"{source}: {err}")

    return None, "; ".join(reasons) or "нет доступных источников"


def pick_format_with_topic(
    db: Session,
    exclude: Optional[set] = None,
    only: Optional[list] = None,
    rng: Optional[random.Random] = None,
) -> Tuple[Optional[str], Optional[dict], dict]:
    """
    Случайный формат, для которого РЕАЛЬНО есть тема.

    Перебирает форматы в случайном порядке и возвращает первый с данными,
    чтобы «Случайно» в админке и автопилот не падали в дни без матчей.

    exclude — форматы, которые нельзя брать (антиповтор в пределах суток).
    only    — ограничить пул (напр. только стартовые форматы).
    """
    r = rng or random
    pool = list(only) if only else list_formats()
    if exclude:
        narrowed = [f for f in pool if f not in exclude]
        if narrowed:
            pool = narrowed
        else:
            logger.warning(
                "topic_router: антиповтор опустошил пул форматов, снимаю ограничение"
            )

    r.shuffle(pool)
    reasons: dict = {}
    for fk in pool:
        topic, err = build_topic(db, fk, rng=r)
        if topic is not None:
            return fk, topic, reasons
        reasons[fk] = err
    return None, None, reasons


def build_topic_or_fallback(
    db: Session,
    format_key: str,
    *,
    exclude: Optional[set] = None,
    rng: Optional[random.Random] = None,
) -> Tuple[Optional[str], Optional[dict], Optional[str]]:
    """
    Тема для формата, а если её НЕТ — тема любого другого доступного.

    Возвращает (реальный_формат, topic, причина_замены).

    ЗАЧЕМ: на автопилоте слот в расписании обязан чем-то закрыться.
    Пример из практики: воскресный «Итоги недели» блокируется порогом
    winrate (17.1% — антиреклама), и раньше слот просто пропадал.
    Правило «пропустить лучше, чем выпустить брак» относится к БРАКУ,
    а не к самому факту публикации: вместо плохого ролика надо
    поставить хороший другой, а не молчать весь день.

    Порядок замены случайный (pick_format_with_topic), поэтому в ленте
    не появится предсказуемого «если воскресенье — всегда цитата».
    """
    topic, err = build_topic(db, format_key, rng=rng)
    if topic is not None:
        return format_key, topic, None

    logger.warning("topic_router: формат '%s' недоступен (%s) -> ищу замену",
                   format_key, err)
    skip = set(exclude or set())
    skip.add(format_key)
    alt_fmt, alt_topic, reasons = pick_format_with_topic(db, exclude=skip, rng=rng)
    if alt_topic is not None:
        return alt_fmt, alt_topic, f"{format_key}: {err}"

    logger.error("topic_router: замены нет ни у одного формата: %s", reasons)
    return None, None, f"{format_key}: {err}; замен нет"


def format_title(format_key: Optional[str]) -> Optional[str]:
    """Человекочитаемое название тематики (для UI/логов)."""
    if not format_key:
        return None
    _special = {"clips": "Хайлайты матча"}
    if format_key in _special:
        return _special[format_key]
    f = FORMATS.get(format_key)
    return f["title"] if f else format_key


def source_title(source: Optional[str]) -> str:
    """Человекочитаемое название источника (для карточки ролика в админке)."""
    return {
        SOURCE_DB: "Наши данные",
        SOURCE_BANK_FOOTBALL: "Банк футбольных тем",
        SOURCE_BANK_QUOTES: "Банк цитат",
        SOURCE_RSS_NEWS: "Новости (RSS)",
        SOURCE_RSS_GOSSIP: "Трансферные слухи (RSS)",
        SOURCE_RSS_MATCH_REPORT: "Отчёты о матчах (RSS)",
        SOURCE_RSS_KNOWLEDGE: "The Knowledge (RSS)",
    }.get(source or "", source or "—")
