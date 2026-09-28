"""
prompts/facts.py — «Факт / образование». Персона: Энциклопедист.

ПЕРЕРАБОТКА 28.08.2026. Было: «объяснить ОДНУ полезную идею про прогнозы,
  вероятности или футбольную аналитику» + правило «говори: прогноз,
  аналитика, ценность (value), перевес». Формат сидел на банке, где 35 тем
  из 40 про беттинг, и любой ролик сползал к ставкам.

  Стало: тема приходит из bank_football (футбольные термины, тактика,
  история, рекорды, курьёзы) со ЗАШИТЫМИ safe_facts и bg_hint. Персона,
  запреты и правило концовки собираются из content_policy — один источник
  правды на все форматы (prompts/persona.py).

  Market-лексика здесь НЕ запрещена: объяснить «подразумеваемую
  вероятность» без слова «коэффициент» нельзя. Запрещены brand и promo —
  ровно то, что делало ролик рекламным.

ЧИСЛА: safe_facts темы — ЕДИНСТВЕННЫЙ источник конкретики. Пустой список =
  числа называть нельзя вообще. Проверяет script_guard, не доверяя промпту.

build(topic, variety, scene_plan) -> (system, user). Чистые строки.
"""
from __future__ import annotations

from typing import Optional

from src.services.video.prompts.persona import build_system_prompt, roles_hint

_FORMAT = "facts"

_ROLE_HINTS = {
    "hook": ("первые 3 секунды: дай КОНКРЕТНЫЙ ТИЗЕР — удивительное число, имя или деталь "  
         "из темы, которая ставит вопрос. НЕ раскрывай объяснение, но НАЗЫВАЙ ПРЕДМЕТ. "  
         "ПЛОХО: «Один факт изменит твой взгляд на футбол.» — без предмета это ничто. "  
         "ХОРОШО: «Офсайд придумали не для честности — а чтобы не скучать.» "  
         "ХОРОШО: «Пеле забил больше тысячи голов. Официально — чуть меньше.» "  
         "До 85 символов."),
    "point_1": "суть факта или первая половина объяснения. До 120 символов",
    "point_2": "развитие: пример, следствие или неожиданная деталь. До 120 символов",
    "takeaway": "что зритель теперь понимает про футбол. До 100 символов",
    "outro_cta": "финальная мысль по теме — БЕЗ призывов и рекламы. До 60 символов",
}


def build(topic: dict, variety: dict, scene_plan: Optional[list] = None) -> tuple:
    roles = scene_plan or ["hook", "point_1", "point_2", "takeaway", "outro_cta"]
    hook_text = (variety or {}).get("hook_text") or ""
    structure = (variety or {}).get("structure") or "problem_solution"

    item = _first_item(topic)
    title = _pick(item, ("title", "topic", "text", "theme"), "")
    angle = _pick(item, ("angle",), "")
    facts = item.get("safe_facts") if isinstance(item.get("safe_facts"), list) else []
    numbers_ok = bool(item.get("numbers_ok", bool(facts)))
    category = item.get("category") or ""

    system = build_system_prompt(
        _FORMAT,
        roles=roles,
        duration_hint="не более 480 символов озвучки суммарно по всем сценам",
        task_line="за 30 секунд объяснить ОДИН любопытный факт о футболе так, "
                  "чтобы зритель захотел пересказать его другу",
        extra_rules=[
            "Одна мысль на ролик. Не пытайся объяснить всё сразу — "
            "недосказанность работает лучше перегруза.",
            "Объясняй как другу за столом, а не как учебник. Термин без "
            "расшифровки — потерянный зритель.",
        ],
    )

    facts_block = (
        "\n".join(f"- {f}" for f in facts) if facts
        else "(конкретных чисел по теме НЕТ — не называй ни одной цифры, "
             "объясняй словами)"
    )
    numbers_rule = (
        "Используй ТОЛЬКО числа из блока фактов выше. Других цифр в тексте "
        "быть не должно."
        if numbers_ok else
        "В ролике НЕ ДОЛЖНО быть НИ ОДНОГО числа: даты, минуты, счёт и "
        "статистику ты не знаешь и придумывать не имеешь права. "
        "Говори словами: «полвека назад», «несколько раз»."
    )

    user = f"""ТЕМА РОЛИКА: {title}
{f'КАТЕГОРИЯ: {category}' if category else ''}

ПОД КАКИМ УГЛОМ РАСКРЫТЬ:
{angle or '(угол не задан — раскрой тему самым любопытным её поворотом)'}

ПРОВЕРЕННЫЕ ФАКТЫ (единственный источник конкретики):
{facts_block}

ПРАВИЛО ЧИСЕЛ: {numbers_rule}

ХУК (обыграй в первой сцене, можешь переформулировать):
{hook_text or '(придумай любопытный зачин про футбол)'}

СТРУКТУРА ПОДАЧИ: {structure}

РОЛИ СЦЕН (порядок и количество соблюдай строго):
{roles_hint(roles, _ROLE_HINTS)}

Верни JSON строго по схеме."""
    return system, user


def _first_item(topic) -> dict:
    """
    Первый элемент темы. Мягко к форме: bank_football кладёт данные в
    items[0], старый topic_bank — тоже, но с другими ключами. Читаем оба,
    чтобы промпт работал и до переключения topic_router.
    """
    if not isinstance(topic, dict):
        return {}
    items = topic.get("items") or []
    if items and isinstance(items[0], dict):
        return items[0]
    return topic


def _pick(d: dict, keys: tuple, default=""):
    for k in keys:
        if isinstance(d, dict) and d.get(k):
            return str(d[k])
    return default
