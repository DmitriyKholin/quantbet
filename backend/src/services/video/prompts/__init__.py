"""
services/video/prompts/ — Промпт-билдеры форматов faceless-видео (Фаза 2.3b).

Каждый модуль формата экспортирует build(topic, variety, scene_plan)
-> (system_prompt, user_prompt). Реестр PROMPT_BUILDERS связывает format_key
(из formats.py) с билдером. script_gen (2.4) берёт билдер отсюда.

ЕДИНЫЙ КОНТРАКТ ответа LLM (все форматы):
{
  "title": str,
  "hook_text": str,
  "scenes": [
    {"role": str, "narration": str, "on_screen": str, "bg_keywords": [str, ...]}
  ],
  "cta_text": str
}

Существующие промпты проекта (ai_analyst/breakdowns) НЕ трогаются.
"""
from __future__ import annotations

from typing import Callable

from src.services.video.prompts import top3 as _top3
from src.services.video.prompts import results as _results
from src.services.video.prompts import facts as _facts
from src.services.video.prompts import reaction as _reaction
from src.services.video.prompts import quote as _quote
from src.services.video.prompts import news as _news

# format_key -> builder(topic, variety, scene_plan) -> (system, user)
PROMPT_BUILDERS: dict[str, Callable] = {
    "top3": _top3.build,
    "results": _results.build,
    "facts": _facts.build,
    "reaction": _reaction.build,
    "quote": _quote.build,
    "news_take": _news.build,
}


def get_prompt_builder(format_key: str) -> Callable:
    """Билдер промпта по ключу формата. KeyError если формат не поддержан."""
    if format_key not in PROMPT_BUILDERS:
        raise KeyError(
            f"Нет промпт-билдера для формата '{format_key}'. "
            f"Доступны: {sorted(PROMPT_BUILDERS.keys())}"
        )
    return PROMPT_BUILDERS[format_key]


# Общий контракт — переиспользуется в system-промптах всех форматов.
JSON_CONTRACT = (
    '{\n'
    '  "title": "строка, заголовок ролика (до 60 симв.)",\n'
    '  "hook_text": "строка, финальный текст хука (первые 3 сек)",\n'
    '  "scenes": [\n'
    '    {\n'
    '      "role": "роль сцены из заданного списка",\n'
    '      "narration": "речь диктора: 1-2 КОРОТКИЕ фразы. Точка вместо запятой — синтезатор делает паузу на точке, и речь звучит живее",\n'
    '      "on_screen": "короткий текст на экране (до 40 симв.)",\n'
    '      "bg_keywords": ["2-3", "англ", "ключа для фона"]\n'
    '    }\n'
    '  ],\n'
    '  "cta_text": "призыв к действию в конце"\n'
    '}'
)
