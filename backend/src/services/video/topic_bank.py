"""
services/video/topic_bank.py — РЕЖИМ C: банк образовательных тем для видео-фабрики.

Назначение: неиссякаемое "топливо" потока (2-3 ролика/день), когда value-тем
режима A мало. Тема здесь — НЕ готовый текст, а БРИФ для LLM (angle + hook_hint),
чтобы script_gen (Фаза 2) писал уникальный скрипт сам (против однообразия).

Контракт возврата ИДЕНТИЧЕН режиму A (fetch_top_value_matches):
    {topic_type, mode, generated_at, count, items:[...]}
— чтобы Фаза 2 не различала источники по структуре.

Ротация "не повторять подряд" (Часть 4): последние N id держим в Redis-списке.
Redis-паттерн 1:1 как в analytics_cache_service.py (sync, decode_responses,
ошибки логируются и НЕ роняют логику — банк обязан работать всегда).
"""
from __future__ import annotations

import random
from typing import Optional

import redis

from src.config import settings
from src.utils.time_utils import utc_now
from src.utils.logger import logger

# Sync-клиент, тот же паттерн, что в analytics_cache_service.py.
redis_client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)

# Ключ и глубина анти-повтора (не повторять последние N тем подряд).
_RECENT_KEY = "qb:video:topic_bank:recent"
_RECENT_KEEP = 12

# --------------------------------------------------------------------------
# БАНК ТЕМ. Каждая тема:
#   id                 — стабильный ключ (для ротации; НЕ менять у существующих)
#   category           — roi | bankroll | value | psychology | basics | stats
#   title              — короткая формулировка темы
#   angle              — под каким углом раскрыть (идёт в промпт LLM)
#   hook_hint          — подсказка зачина (стыкуется с банком хуков)
#   recommended_format — educational (пока единственный для режима C)
#   recommended_style  — minimal | neon | sport | cinema
# Текст ролика НЕ хардкодим — его пишет LLM по angle/hook_hint.
# --------------------------------------------------------------------------
TOPIC_BANK: list[dict] = [
    # ---- BASICS (азы ставок/аналитики) ----
    {"id": "basics_what_is_value", "category": "basics",
     "title": "Что такое value-ставка за 30 секунд",
     "angle": "Простое объяснение: value = когда наша оценка вероятности выше, чем заложено в коэффициенте. Без формул, на бытовом примере.",
     "hook_hint": "shock_number", "recommended_format": "educational", "recommended_style": "minimal"},
    {"id": "basics_implied_prob", "category": "basics",
     "title": "Как коэффициент превращается в вероятность",
     "angle": "Показать формулу 1/коэффициент как 'подразумеваемую вероятность', объяснить почему сумма > 100% (маржа).",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "minimal"},
    {"id": "basics_margin", "category": "basics",
     "title": "Маржа букмекера: где прячется его прибыль",
     "angle": "Объяснить overround на примере: почему на монетке дают не 2.0, а 1.90. Как маржа съедает игрока.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "sport"},
    {"id": "basics_odds_formats", "category": "basics",
     "title": "Десятичные, дробные, американские коэффициенты",
     "angle": "Быстрый перевод между форматами коэффициентов, какой где используют.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "minimal"},
    {"id": "basics_fair_odds", "category": "basics",
     "title": "Что такое 'честный' коэффициент",
     "angle": "Fair odds = коэффициент без маржи. Как его прикинуть и зачем он нужен для поиска value.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "minimal"},

    # ---- VALUE (поиск и суть преимущества) ----
    {"id": "value_edge_meaning", "category": "value",
     "title": "Что такое 'edge' и почему это главное число",
     "angle": "Edge = насколько наша вероятность выше рыночной. Почему без положительного edge ставка бессмысленна в долгую.",
     "hook_hint": "shock_number", "recommended_format": "educational", "recommended_style": "neon"},
    {"id": "value_why_market_wrong", "category": "value",
     "title": "Может ли рынок ошибаться",
     "angle": "Рынок эффективен, но не идеален: почему на нишевых лигах/поздних линиях бывает value.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "cinema"},
    {"id": "value_favorite_longshot", "category": "value",
     "title": "Ловушка фаворитов и лонгшотов",
     "angle": "Favorite-longshot bias: почему любители переоценивают аутсайдеров, а недооценивают фаворитов.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "sport"},
    {"id": "value_sample_size", "category": "value",
     "title": "Почему 10 ставок ничего не доказывают",
     "angle": "Роль размера выборки: короткая серия — это шум. Сколько ставок нужно, чтобы edge проявился.",
     "hook_hint": "shock_number", "recommended_format": "educational", "recommended_style": "minimal"},
    {"id": "value_line_shopping", "category": "value",
     "title": "Почему важно сравнивать коэффициенты",
     "angle": "Line shopping: разница в коэффициентах между конторами напрямую превращается в прибыль/убыток.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "sport"},

    # ---- ROI / результаты ----
    {"id": "roi_what_is", "category": "roi",
     "title": "ROI: как честно измерить результат",
     "angle": "ROI = прибыль / оборот. Почему это честнее, чем '+X денег', и как его не приукрасить.",
     "hook_hint": "shock_number", "recommended_format": "educational", "recommended_style": "neon"},
    {"id": "roi_variance", "category": "roi",
     "title": "Почему даже +EV стратегия может быть в минусе",
     "angle": "Дисперсия: положительное матожидание не гарантирует прибыль на короткой дистанции.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "cinema"},
    {"id": "roi_yield_vs_profit", "category": "roi",
     "title": "Yield против абсолютной прибыли",
     "angle": "Почему процент доходности говорит о качестве стратегии больше, чем сумма выигрыша.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "minimal"},
    {"id": "roi_drawdown", "category": "roi",
     "title": "Просадка: то, к чему надо быть готовым",
     "angle": "Что такое drawdown, почему даже сильные стратегии проходят через долгие минусовые периоды.",
     "hook_hint": "shock_number", "recommended_format": "educational", "recommended_style": "cinema"},

    # ---- BANKROLL / управление банком ----
    {"id": "bankroll_what_is", "category": "bankroll",
     "title": "Банкролл-менеджмент за 30 секунд",
     "angle": "Что такое банк, почему нельзя ставить 'на всё', принцип фиксированной доли.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "minimal"},
    {"id": "bankroll_flat", "category": "bankroll",
     "title": "Флэт: самая недооценённая стратегия",
     "angle": "Ставки равным размером. Почему новичкам это спасает банк лучше 'догонов'.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "sport"},
    {"id": "bankroll_kelly", "category": "bankroll",
     "title": "Критерий Келли простыми словами",
     "angle": "Как Келли связывает размер ставки с edge и коэффициентом. Почему дробный Келли безопаснее.",
     "hook_hint": "shock_number", "recommended_format": "educational", "recommended_style": "neon"},
    {"id": "bankroll_martingale_trap", "category": "bankroll",
     "title": "Почему мартингейл разоряет",
     "angle": "Разбор догона: как удвоение ставки после проигрыша математически ведёт к нулю.",
     "hook_hint": "shock_number", "recommended_format": "educational", "recommended_style": "cinema"},
    {"id": "bankroll_unit_size", "category": "bankroll",
     "title": "Что такое 'единица' ставки",
     "angle": "Понятие unit, почему профи считают результат в единицах, а не в деньгах.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "minimal"},

    # ---- PSYCHOLOGY / дисциплина ----
    {"id": "psy_tilt", "category": "psychology",
     "title": "Тильт: главный враг банка",
     "angle": "Эмоциональные ставки после проигрыша. Почему тильт опаснее плохого прогноза.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "cinema"},
    {"id": "psy_chasing", "category": "psychology",
     "title": "Погоня за отыгрышем",
     "angle": "Loss chasing: как желание 'вернуть своё' ломает дисциплину и стратегию.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "cinema"},
    {"id": "psy_confirmation_bias", "category": "psychology",
     "title": "Мы видим то, во что верим",
     "angle": "Confirmation bias в ставках: как болельщик выбирает данные под свою любимую команду.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "minimal"},
    {"id": "psy_recency", "category": "psychology",
     "title": "Ловушка последних матчей",
     "angle": "Recency bias: почему '3 победы подряд' переоцениваются, а базовая сила команды забывается.",
     "hook_hint": "shock_number", "recommended_format": "educational", "recommended_style": "sport"},
    {"id": "psy_discipline", "category": "psychology",
     "title": "Скучная дисциплина побеждает азарт",
     "angle": "Почему системный подход и записи ставок важнее 'нюха'. Ставки — это про процесс.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "minimal"},

    # ---- STATS / модели / данные ----
    {"id": "stats_xg", "category": "stats",
     "title": "Что такое xG (ожидаемые голы)",
     "angle": "xG объясняет качество моментов, а не только счёт. Почему команда может 'наиграть' на победу и проиграть.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "sport"},
    {"id": "stats_elo", "category": "stats",
     "title": "Рейтинг Эло в футболе",
     "angle": "Как Эло оценивает силу команд и учитывает домашнее преимущество. Простыми словами.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "neon"},
    {"id": "stats_poisson", "category": "stats",
     "title": "Как модель предсказывает счёт",
     "angle": "Идея распределения Пуассона для голов: почему 2:1 вероятнее 5:4, без формул.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "neon"},
    {"id": "stats_calibration", "category": "stats",
     "title": "Что значит 'откалиброванная' вероятность",
     "angle": "Калибровка: если модель говорит 30%, то в 30% случаев это и происходит. Почему это важнее 'угадал/не угадал'.",
     "hook_hint": "shock_number", "recommended_format": "educational", "recommended_style": "cinema"},
    {"id": "stats_home_advantage", "category": "stats",
     "title": "Домашнее преимущество: миф или факт",
     "angle": "Сколько реально стоит игра дома в цифрах, почему без болельщиков оно падало.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "sport"},
    {"id": "stats_clv", "category": "stats",
     "title": "CLV: как понять что ты обыгрываешь рынок",
     "angle": "Closing Line Value: если твой коэффициент был выше закрывающего — ты нашёл value, даже при проигрыше.",
     "hook_hint": "shock_number", "recommended_format": "educational", "recommended_style": "neon"},

    # ---- ещё basics/value для объёма ----
    {"id": "basics_over_under", "category": "basics",
     "title": "Тоталы: больше/меньше на пальцах",
     "angle": "Как читать линию тотала 2.5, что значит возврат на границе.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "sport"},
    {"id": "basics_handicap", "category": "basics",
     "title": "Фора простыми словами",
     "angle": "Что такое гандикап -1.5 / +1.5, зачем он нужен на неравных матчах.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "sport"},
    {"id": "value_closing_line", "category": "value",
     "title": "Закрывающая линия — самый честный судья",
     "angle": "Почему closing line считается лучшей оценкой вероятности и эталоном для проверки себя.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "cinema"},
    {"id": "psy_bankroll_emotions", "category": "psychology",
     "title": "Ставь столько, чтобы спать спокойно",
     "angle": "Связь размера ставки и эмоций: если ставка мешает спать — она слишком большая.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "minimal"},
    {"id": "roi_long_run", "category": "roi",
     "title": "Дистанция решает всё",
     "angle": "Почему ставки — это игра больших чисел, и один вечер ничего не значит.",
     "hook_hint": "shock_number", "recommended_format": "educational", "recommended_style": "cinema"},
    {"id": "stats_form_vs_strength", "category": "stats",
     "title": "Форма или класс: что важнее",
     "angle": "Почему базовая сила команды устойчивее краткосрочной формы для прогноза.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "sport"},
    {"id": "bankroll_diversification", "category": "bankroll",
     "title": "Не клади всё в один матч",
     "angle": "Диверсификация ставок: почему распределение риска снижает шанс разорения.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "minimal"},
    {"id": "value_odds_movement", "category": "value",
     "title": "О чём говорит движение коэффициента",
     "angle": "Почему линия двигается: деньги, новости, составы. Как читать дрейф коэффициента.",
     "hook_hint": "question", "recommended_format": "educational", "recommended_style": "neon"},
    {"id": "basics_bet_types", "category": "basics",
     "title": "Одиночка, экспресс, система",
     "angle": "Чем отличаются типы ставок и почему экспрессы съедают edge быстрее.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "minimal"},
    {"id": "psy_hindsight", "category": "psychology",
     "title": "«Я же знал!» — обман памяти",
     "angle": "Hindsight bias: после матча всё кажется очевидным. Почему это мешает учиться на ставках.",
     "hook_hint": "did_you_know", "recommended_format": "educational", "recommended_style": "cinema"},
]

# Допустимые категории (для валидации/админки).
CATEGORIES = sorted({t["category"] for t in TOPIC_BANK})


def list_categories() -> list[str]:
    """Список категорий банка (для фильтров в админке, Фаза 6+)."""
    return list(CATEGORIES)


def bank_size() -> int:
    """Кол-во тем в банке (диагностика)."""
    return len(TOPIC_BANK)


def _get_recent_ids() -> list[str]:
    """Последние выданные id из Redis. Ошибка Redis -> пустой список (фолбэк)."""
    try:
        return redis_client.lrange(_RECENT_KEY, 0, _RECENT_KEEP - 1) or []
    except Exception as e:
        logger.error(f"❌ topic_bank: чтение recent из Redis не удалось: {e}")
        return []


def _push_recent_id(topic_id: str) -> None:
    """Запомнить выданный id (LPUSH + LTRIM). Ошибка Redis -> просто лог, не падаем."""
    try:
        redis_client.lpush(_RECENT_KEY, topic_id)
        redis_client.ltrim(_RECENT_KEY, 0, _RECENT_KEEP - 1)
    except Exception as e:
        logger.error(f"❌ topic_bank: запись recent в Redis не удалась: {e}")


def _to_item(topic: dict) -> dict:
    """Наружу отдаём только публичные поля брифа (без внутренних служебных)."""
    return {
        "topic_id": topic["id"],
        "category": topic["category"],
        "title": topic["title"],
        "angle": topic["angle"],
        "hook_hint": topic["hook_hint"],
        "recommended_format": topic["recommended_format"],
        "recommended_style": topic["recommended_style"],
    }


def fetch_educational_topic(
    limit: int = 1,
    category: Optional[str] = None,
    seed: Optional[int] = None,
) -> dict:
    """
    РЕЖИМ C: выдать образовательную тему(ы) для видео.

    Контракт возврата ИДЕНТИЧЕН режиму A:
        {topic_type, mode, generated_at, count, items:[...]}

    Правила:
      - анти-повтор: не выдаём темы из последних _RECENT_KEEP (Redis; при сбое — игнор);
      - при желании фильтр по category;
      - seed делает выбор воспроизводимым (для тестов).
    """
    rng = random.Random(seed)

    pool = TOPIC_BANK
    if category:
        pool = [t for t in pool if t["category"] == category]
        if not pool:
            logger.warning(f"⚠️ topic_bank: нет тем в категории '{category}', беру весь банк.")
            pool = TOPIC_BANK

    recent = set(_get_recent_ids())
    fresh = [t for t in pool if t["id"] not in recent]
    # Если все недавно выданы (маленький пул) — сбрасываем ограничение.
    candidates = fresh if fresh else pool

    limit = max(1, min(int(limit), len(candidates)))
    picked = rng.sample(candidates, limit)

    for t in picked:
        _push_recent_id(t["id"])

    return {
        "topic_type": "educational",
        "mode": "C",
        "generated_at": utc_now().isoformat(),
        "count": len(picked),
        "items": [_to_item(t) for t in picked],
    }
