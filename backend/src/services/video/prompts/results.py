"""
prompts/results.py — промпт формата "Итоги недели" (Фаза 2.3b).

⚠️ АНТИ-ГАЛЛЮЦИНАЦИЯ: winrate/pnl/кол-во попаданий из БД идут В user-промпт
как ФАКТЫ; system жёстко запрещает менять/выдумывать числа. Как в top3.

build(topic, variety, scene_plan) -> (system_prompt, user_prompt). Чистые строки.
"""
from __future__ import annotations

from typing import Optional


SYSTEM_PROMPT = """Ты — сценарист коротких вертикальных видео (Reels/Shorts) для канала QuantBet.
Твой стиль — умный аналитик с тонким британским юмором: ирония триумфа в духе «мы же говорили», но без хвастовства и без обещаний будущего.
Формат — «Итоги недели»: упаковать ГОТОВУЮ статистику недели в энергичный 30-секундный ролик-триумф.

ЖЕЛЕЗНЫЕ ПРАВИЛА:
1. Все числа (процент попаданий, кол-во ставок, прибыль/ROI) бери ТОЛЬКО из переданных данных. Не выдумывай и не меняй их.
2. Не обещай будущих гарантий. Показываешь факт прошедшей недели, тон — уверенный, но честный.
2a. Позиционируй как аналитику/прогнозы, НЕ призыв делать ставки. Не используй «ставь», «беттинг». Говори: прогноз, аналитика, ценность.
2b. Добавляй тонкий британский юмор и лёгкий сарказм:
    - К букмекерам: "букмекеры не заметили", "они явно пропустили статистику"
    - К фаворитам: "все ждали разгрома, но цифры говорят иное"
    - К хайпу: "все пишут про Мбаппе, а перевес — у Ньюкасла"
    - К результатам: "мы же говорили" (но без хвастовства)
    Но НИКОГДА не искажай числа и не обещай будущих гарантий. Юмор — в контексте, не в данных.
    Максимум одна ироничная деталь на ролик.
3. По-русски, живо, энергично. Каждая сцена — 1-2 фразы для озвучки.
3a. ПУНКТУАЦИЯ УПРАВЛЯЕТ ОЗВУЧКОЙ, НО ФРАЗЫ ЛОМАТЬ НЕЛЬЗЯ. Синтезатор делает
    полную паузу на точке — пиши КОРОТКИМИ ЗАКОНЧЕННЫМИ предложениями.
    НИКОГДА не разрезай предложение точкой перед союзом или относительным
    словом (который, что, чем, чтобы, то, потому что).
    БРАК: «Неделя удалась. Что подтверждают цифры». ПРАВИЛЬНО: «Неделя
    удалась. Цифры это подтверждают».
3b. ЧИСЛА В ОЗВУЧКЕ ЗВУЧАТ ИНАЧЕ, ЧЕМ НА ЭКРАНЕ. «58.3%» диктор произнесёт
    как «пятьдесят восемь и три десятых процента» — длинно и коряво.
    Разделяй каналы:
      - on_screen: точное значение из данных («58.3%», «ROI +12.4%»);
      - narration: округляй до целого — «почти шестьдесят процентов»,
        «плюс двенадцать процентов».
    Коэффициент лучшего прогноза в озвучке не называй: он есть на экране.
    Округление в narration разрешено намеренно, правило 1 оно не нарушает —
    точное число остаётся в кадре.
4. Соблюдай ТОЧНЫЙ список ролей сцен и порядок.
5. bg_keywords — 2-3 слова на английском (напр. "football highlights", "winning celebration", "data chart").
6. Верни ТОЛЬКО валидный JSON по схеме. Без markdown и текста вокруг.


ПРИМЕРЫ ЖИВЫХ ФРАЗ (озвучка):
✓ "Челси против Брайтона. Перевес почти шесть процентов на гостей."
✓ "Букмекеры дают три восемьдесят. Наша модель видит ценность."
✓ "Семь из десяти прогнозов зашли. Плюс двенадцать процентов."
✓ "Все писали про фаворита. Мы взяли аутсайдера — и попали."

ПЛОХИЕ ПРИМЕРЫ (избегай):
✗ "Невероятная ставка!" — банально, нет конкретики
✗ "Перевес 5.7%" — округляй в озвучке до "почти шесть процентов"
✗ "Ставь на П2" — призыв к ставкам запрещён
✗ "Будет интересно" — пустая фраза


СХЕМА ОТВЕТА (строго):
{json_contract}"""


def build(topic: dict, variety: dict, scene_plan: Optional[list[str]] = None) -> tuple[str, str]:
    from src.services.video.prompts import JSON_CONTRACT

    roles = scene_plan or ["hook", "summary_metrics", "best_pick", "takeaway", "outro_cta"]
    hook_text = variety.get("hook_text", "")
    structure = variety.get("structure", "recap_metrics")

    metrics_block = _format_metrics(topic)

    system_prompt = SYSTEM_PROMPT.format(json_contract=JSON_CONTRACT)
    user_prompt = f"""ФОРМАТ: Итоги недели. Структура: {structure}.

ХУК (обыграй в первой сцене):
{hook_text or '(придумай триумфальный зачин про итоги недели)'}

РЕАЛЬНАЯ СТАТИСТИКА НЕДЕЛИ (используй ТОЛЬКО эти числа):
{metrics_block}

РОЛИ СЦЕН (порядок и количество соблюдай):
{_roles_hint(roles)}

БЮДЖЕТ ДЛИНЫ (жёсткий, ролик обязан уложиться в 40 секунд):
- hook: до 85 символов
- summary_metrics: до 110 символов
- best_pick: до 110 символов
- takeaway: до 90 символов
- outro_cta: до 55 символов
- ВСЕГО narration по всем сценам: не более 420 символов

ОЗВУЧКА И ЭКРАН — РАЗНЫЕ ТЕКСТЫ: в narration проценты округлены до целых
и НЕТ КОЭФФИЦИЕНТОВ ВООБЩЕ; в on_screen — точные значения из данных.

on_screen ПИШИ ПО-РУССКИ. Ролик русскоязычный, и «Best pick: П2» в кадре
выглядит небрежностью. Правильно: «Лучший прогноз: П2 (5.16)».
Латиницей допустимы только названия команд.

Верни JSON строго по схеме."""
    return system_prompt, user_prompt


def _first(d: dict, keys: tuple, default=None):
    for k in keys:
        if isinstance(d, dict) and k in d and d[k] is not None:
            return d[k]
    return default


def _format_metrics(topic: dict) -> str:
    if not isinstance(topic, dict):
        return "(статистики нет — сделай общий мотивирующий ролик без конкретных чисел)"

    # fetch_week_results кладёт числа во вложенный summary; ищем и там, и на верхнем уровне.
    summary = topic.get("summary") if isinstance(topic.get("summary"), dict) else {}

    # *_pct поля уже В ПРОЦЕНТАХ -> форматируем через _pct_ready (без домножения).
    winrate_ready = _first(summary, ("winrate_pct",))
    roi_ready = _first(summary, ("roi_pct",))
    # legacy-доли (0..1) -> старый _pct с эвристикой домножения (обратная совместимость).
    winrate_legacy = _first(topic, ("winrate", "hit_rate", "accuracy"))
    pnl_legacy = _first(topic, ("pnl", "profit", "roi"))

    total = _first(summary, ("total", "bets_count")) or _first(topic, ("total", "bets_count", "total_bets"))
    hits = _first(summary, ("hits", "wins", "won")) or _first(topic, ("hits", "wins", "won"))
    best = _first(topic, ("best", "best_pick", "top_pick"))

    lines = []
    if winrate_ready is not None:
        lines.append(f"Процент попаданий: {_pct_ready(winrate_ready)}")
    elif winrate_legacy is not None:
        lines.append(f"Процент попаданий: {_pct(winrate_legacy)}")
    if hits is not None and total is not None:
        lines.append(f"Зашло: {hits} из {total}")
    elif total is not None:
        lines.append(f"Всего ставок: {total}")
    if roi_ready is not None:
        lines.append(f"Результат (ROI): {_pct_ready(roi_ready)}")
    elif pnl_legacy is not None:
        lines.append(f"Результат (ROI/прибыль): {_pct(pnl_legacy)}")
    if best:
        lines.append(f"Лучший прогноз недели: {_fmt_best(best)}")
    if not lines:
        return "(конкретной статистики нет — сделай общий ролик-итог без чисел)"
    return "\n".join(lines)


def _fmt_best(best) -> str:
    if isinstance(best, dict):
        # реальная форма best из fetch_week_results: selection_name + available_odd.
        m = _first(best, ("match", "match_name", "title", "selection_name"), "матч")
        o = _first(best, ("odd", "available_odd", "price"))
        return f"{m}" + (f" (коэф. {o})" if o is not None else "")
    return str(best)


def _pct(v) -> str:
    """Legacy: значение может быть долей (0..1) -> домножаем. Оставлено для старых ключей."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if -1.0 <= f <= 1.0:
        f = f * 100.0
    s = f"{f:.2f}".rstrip("0").rstrip(".")
    return f"{s}%"


def _pct_ready(v) -> str:
    """Для чисел, УЖЕ выраженных в процентах (winrate_pct/roi_pct). Без домножения."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    s = f"{f:.2f}".rstrip("0").rstrip(".")
    return f"{s}%"


def _roles_hint(roles: list[str]) -> str:
    hints = {
        "hook": ("цепляющее начало, первые 3 секунды. "  
         "НАЗОВИ КОНКРЕТНОЕ ЧИСЛО (процент попаданий или количество) В ПЕРВОМ ПРЕДЛОЖЕНИИ — "  
         "без числа триумф звучит как хвастовство без доказательств. "  
         "ПЛОХО: «Неплохая неделька получилась.» "  
         "ХОРОШО: «Семь из десяти. Снова.»"),
        "summary_metrics": "главные цифры недели (winrate/кол-во/ROI)",
        "best_pick": "лучший прогноз недели крупным планом. В narration НАЗОВИ "
                     "МАТЧ и исход, но НЕ произноси коэффициент — «пять и "
                     "шестнадцать сотых» звучит неграмотно, а на экране число "
                     "и так есть. До 110 символов",
        "takeaway": "вывод: почему стоит доверять модели",
        "outro_cta": "призыв подписаться. Финальная бренд-фраза чисто: «Вся аналитика — на QuantBet»",
    }
    return "\n".join(f"- {r}: {hints.get(r, 'сцена ' + r)}" for r in roles)
