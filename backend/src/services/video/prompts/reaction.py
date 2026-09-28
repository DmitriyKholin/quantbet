"""
prompts/reaction.py — «Реакция на матч». Персона: Дерзкий колумнист.

ПЕРЕРАБОТКА 28.08.2026. Было: связка «модель дала прогноз -> вот что
  произошло», источник — bet_decisions из нашей БД. Формат был не про матч,
  а про нас: реклама точности сервиса под видом реакции. Эта драматургия
  осталась у формата results, где она уместна.

  Стало: разбор ЧУЖОГО состоявшегося матча по отчёту из RSS, со стороны и
  с сарказмом. Источник — rss_sources категории match_report (Guardian PL:
  «Fulham 2-3 Chelsea», лид 400-900 символов).

РОЛИ СЦЕН СОХРАНЕНЫ (на них завязаны backgrounds и compose), но их СМЫСЛ
  переосмыслен и ложится на разбор матча естественно:
      prediction -> чего ждали от матча / как он начинался
      result     -> чем всё закончилось на самом деле
  Так контраст «ожидание -> реальность» работает на сарказм, а ключи ролей
  остаются прежними и визуальный слой не ломается.

ФАКТЫ: только из отчёта. Счёт, авторы голов, минуты — если их нет в тексте,
  их нет и в ролике. Источники англоязычные, поэтому блок перевода с
  запретом латиницы в озвучке включается автоматически.

build(topic, variety, scene_plan) -> (system, user). Чистые строки.
"""
from __future__ import annotations

import re
from typing import Optional

from src.services.video.prompts.persona import build_system_prompt, roles_hint

_FORMAT = "reaction"

_ROLE_HINTS = {
    "hook": ("первые 3 секунды: НАЗОВИ КОМАНДЫ ИЛИ СЧЁТ В ПЕРВЫХ ТРЁХ СЛОВАХ. "  
         "Зритель не знает, о каком матче ролик — скажи ему сразу, потом ирония. "  
         "ПЛОХО: «Наша модель не ошиблась. Как обычно.» "  
         "ХОРОШО: «Ноттингем Форест потерял победу на 89-й минуте. Виктор Муньос не согласен.» "  
         "До 85 символов."),
    "prediction": "чего ждали от этой игры или как она начиналась — "
                  "почва для контраста. До 120 символов",
    "result": "что произошло на самом деле: счёт и ключевой момент. До 130 символов",
    "outro_cta": "ударная финальная реплика. НИКАКИХ призывов. До 60 символов",
}

# Счёт из заголовка вида «Fulham 2-3 Chelsea» — самый надёжный факт отчёта.
_SCORE_RE = re.compile(r"\b(\d{1,2})\s*[:\-–]\s*(\d{1,2})\b")


def build(topic: dict, variety: dict, scene_plan: Optional[list] = None) -> tuple:
    roles = scene_plan or ["hook", "prediction", "result", "outro_cta"]
    hook_text = (variety or {}).get("hook_text") or ""
    structure = (variety or {}).get("structure") or "fact_result"

    item = _first_item(topic)
    title = _pick(item, ("title", "match_name"), "")
    summary = _pick(item, ("summary", "description"), "")
    source = _pick(item, ("source",), "")
    lang = _pick(item, ("lang",), "ru")
    needs_tr = (topic or {}).get("needs_translation", lang != "ru")

    score = ""
    m = _SCORE_RE.search(title)
    if m:
        score = f"{m.group(1)}:{m.group(2)}"

    system = build_system_prompt(
        _FORMAT,
        roles=roles,
        duration_hint="не более 400 символов озвучки суммарно по всем сценам",
        task_line="за 25 секунд разобрать состоявшийся матч со стороны — "
                  "коротко, зло и точно",
        extra_rules=[
            "ЕДИНСТВЕННЫЙ источник фактов — отчёт о матче в запросе. Счёт, "
            "авторов голов и минуты бери только оттуда. Чего в тексте нет — "
            "того не было.",
            "Ты смотришь на матч со стороны, а не болеешь. Никаких «мы» и "
            "«наши»: у тебя нет любимой команды, у тебя есть мнение.",
            "Язви по поводу игры и решений, а не по поводу людей. Никаких "
            "оскорблений, внешности и личной жизни.",
            "Контраст «чего ждали — что вышло» и есть двигатель этого формата. "
            "Стройся на нём.",
        ],
        needs_translation=bool(needs_tr),
    )

    score_line = (
        f"\nСЧЁТ ИЗ ЗАГОЛОВКА: {score} — это проверенный факт, используй его."
        if score else
        "\n⚠️ Счёт в заголовке не указан: бери его из текста отчёта, а если "
        "и там нет — НЕ называй счёт вообще."
    )

    user = f"""ОТЧЁТ О МАТЧЕ (единственный источник фактов):
---
Заголовок: {title or '—'}
Текст: {summary or '—'}
Источник: {source or '—'}
Язык оригинала: {'английский' if lang != 'ru' else 'русский'}
---{score_line}

ХУК (задай тон первой сценой):
{hook_text or '(придумай язвительный заход по этому матчу)'}

СТРУКТУРА ПОДАЧИ: {structure}

РОЛИ СЦЕН (порядок и количество соблюдай строго):
{roles_hint(roles, _ROLE_HINTS)}

ПРОВЕРЬ СЕБЯ ПЕРЕД ОТВЕТОМ:
- каждое число и каждое имя в тексте есть в отчёте выше;
- в narration нет латинских букв — все названия по-русски;
- нет ни слова про сервис, ставки, коэффициенты и подписку;
- финал — реплика, а не призыв.

Верни JSON строго по схеме."""
    return system, user


def _first_item(topic) -> dict:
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
