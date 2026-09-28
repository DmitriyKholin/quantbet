"""
services/video/script_gen.py — интегратор Фазы 2.4 (+ визуал: match_ctx в сцены).

Связывает: variety (build_variety) + topic (topics.*) + prompt-builder (prompts.*)
+ LLM (llm_client.generate_script_json) -> запись в ORM GeneratedScript.

Принципы:
- dry_run=True: собрать промпты, вернуть их, НИЧЕГО не звать в LLM и не писать в БД.
- Хук с плейсхолдерами рендерится реальными числами из topic ДО отправки в LLM.
- LLM-фейл (None) -> status='error' + error_message, НЕ крашим.
- Сессия: owns_session = db is None, try/finally close.

ВИЗУАЛ-АПГРЕЙД (Блок 1.3): после получения сцен от LLM ОБОГАЩАЕМ каждую сцену
полем match_ctx (реальные команды/лига/коэф) по её роли. Это доезжает в
backgrounds.py (точный запрос фона) и compose.py (оверлей матча). 0 правок
data-логики — только добавляем ключ в dict сцены.

Маппинг роль -> item (topic.items отсортирован по edge DESC, items[0]=сильнейший):
  pick_1 -> items[0]   (главный, самый сильный edge)
  pick_2 -> items[1]
  pick_3 -> items[2]
  best_pick -> topic['best'] (fallback items[0])   # results
  prediction/result -> items[0]                    # reaction (один матч)
  hook/outro_cta/takeaway/summary_metrics/point_*/quote_body -> None (generic)
"""
from __future__ import annotations

import logging
import re
from typing import Optional

from src.db.database import SessionLocal
from src.db.models import GeneratedScript
from src.services.video.variety import build_variety
from src.services.video.formats import get_format
from src.services.video.prompts import get_prompt_builder
from src.services.video.llm_client import call_llm
from src.services.video.backgrounds import parse_teams, canon_team
from src.services.video.script_guard import check_script, check_scene_roles

logger = logging.getLogger(__name__)

_PLACEHOLDER_RE = re.compile(r"\{([a-z_]+)\}")

# роль pick_N -> индекс item (pick_1 -> 0, pick_2 -> 1, pick_3 -> 2)
_PICK_ROLE_TO_INDEX = {"pick_1": 0, "pick_2": 1, "pick_3": 2}
# роли, которые тянут ctx из items[0] (единственный матч reaction)
_FIRST_ITEM_ROLES = {"prediction", "result"}


# Символов narration в секунду — ЗАМЕРЕНО по реальным роликам, отдельно на
# формат. Единой константы быть не может: "27.3%" — это 5 символов текста и
# ~8 слов речи. Форматы с плотными числами (top3/results) звучат заметно
# дольше при той же длине текста, чем текстовые (facts/news_take).
# Замеры: top3 #18 = 10.8 | reaction #16 = 10.4 | facts #14 = 11.6 | news #13 = 14.1
# (последние три сняты на старом темпе -> ниже добавлена поправка на ускорение).
_CHARS_PER_SEC_BY_FORMAT = {
    "top3":      10.1,   # замер 10.8 на +18% -> пересчёт на +10%
    "results":   11.1,   # замер 11.9 на +22% -> пересчёт на +14%
    "reaction":  10.6,   # оценка, пересчёт на +13%
    "facts":     11.7,   # замер 12.2 на +8% -> пересчёт на +4%
    "quote":     12.6,   # замер 13.1 на +4% -> пересчёт на +0%
    "news_take": 14.4,   # оценка, пересчёт на +14%
}
_CHARS_PER_SEC_DEFAULT = 11.0   # консервативно для неизвестного формата
_CTA_CARD_SEC = 2.6          # финальная карточка, добавляется в compose


def _char_budget(fmt: dict) -> int:
    """Потолок символов narration, при котором ролик влезет в лимит формата."""
    hi = (fmt.get("duration_range_sec") or (0, 45))[1]
    cps = _CHARS_PER_SEC_BY_FORMAT.get(fmt.get("key"), _CHARS_PER_SEC_DEFAULT)
    return int(max(1.0, float(hi) - _CTA_CARD_SEC) * cps)


def _narration_chars(scenes) -> int:
    """Сумма символов озвучиваемого текста по всем сценам."""
    if not isinstance(scenes, list):
        return 0
    return sum(len((sc.get("narration") or "")) for sc in scenes if isinstance(sc, dict))


def _first(d: dict, keys: tuple, default=None):
    for k in keys:
        if isinstance(d, dict) and k in d and d[k] is not None:
            return d[k]
    return default


def _build_match_ctx(item: dict) -> Optional[dict]:
    """Собирает match_ctx из одного topic-item (сырые + каноничные имена)."""
    if not isinstance(item, dict):
        return None
    match_name = item.get("match_name") or ""
    home_raw, away_raw = parse_teams(match_name)
    if not home_raw:
        return None
    return {
        "match_name": match_name,
        "home": home_raw,                    # сырое (для оверлея кириллицей)
        "away": away_raw,
        "home_q": canon_team(home_raw),      # каноничное (для стокового запроса)
        "away_q": canon_team(away_raw),
        "league": item.get("league_name"),
        "league_code": item.get("league_code"),
        "market": item.get("market_type"),
        "selection": item.get("selection_name"),
        "odd": item.get("available_odd"),
        "edge": item.get("edge_pct"),
        "our_prob_pct": item.get("our_prob_pct"),
    }


def _enrich_scenes_with_ctx(scenes: list, topic: dict) -> list:
    """
    Добавляет scene['match_ctx'] по роли сцены. Не мутирует исходные dict LLM
    (создаёт поверхностную копию каждой сцены). Роли без матча -> ctx=None.

    Мягко к форме: если сцена не dict / нет роли / нет данных -> сцена без ctx.
    """
    if not isinstance(scenes, list) or not isinstance(topic, dict):
        return scenes
    items = topic.get("items") or []
    best = topic.get("best") if isinstance(topic.get("best"), dict) else None

    # === ВИЗУАЛЬНЫЕ ПОДСКАЗКИ ТЕМЫ (bg_hint / entity_hint) ===========
    # bg_hint — готовый ПРОВЕРЕННЫЙ английский запрос фона из банка тем.
    # Нужен потому, что bg_keywords от LLM на практике мусорные: живой
    # прогон 28.08.2026 дал «poker face», «money rain», «fashion runway» —
    # backgrounds отбрасывает их как не-футбол, и сцена падает в generic.
    #
    # entity_hint — персона темы. Для банков лежит в самой теме (цитата
    # Кройфа -> фото Кройфа). Для RSS его нет, поэтому достаём имя из
    # заголовка+лида чистой регуляркой БЕЗ обращения к сети: в разборе
    # «Fulham 2-3 Chelsea: Cole Palmer capped...» в кадр попадёт настоящий
    # Палмер, а не абстрактный стоковый футболист. Само фото ищет
    # backgrounds, и у него есть негативный кэш на неудачные имена.
    src_item = items[0] if items and isinstance(items[0], dict) else {}
    hint_list = src_item.get("bg_hint")
    theme_bg_hint = list(hint_list) if isinstance(hint_list, (list, tuple)) else []
    theme_entity = src_item.get("entity_hint")

    if not theme_entity:
        try:
            from src.services.video.entity_images import (
                extract_person_candidates, get_person_image)
            # Ищем имя и в теме, и в САМОМ сценарии. В заголовке RSS имени
            # часто нет, а в тексте оно почти всегда есть: в ролике про
            # форму Барселоны «Лионеля Месси» встретилось только в narration.
            narr = " ".join(
                (sc.get("narration") or "") for sc in scenes
                if isinstance(sc, dict)
            )
            text = (f"{src_item.get('title') or ''}. "
                    f"{src_item.get('summary') or ''}. {narr}")
            # ПРОВЕРЯЕМ кандидатов, а не берём первого. Без проверки в герои
            # уходили «Football Weekly» (подкаст) и «Nottingham Forest»
            # (клуб) — оба выглядят как имя, но человеком не являются.
            # get_person_image кэширует и удачи, и промахи, так что цикл
            # обходится дёшево и не бьёт по API на каждой генерации.
            for cand in extract_person_candidates(text, limit=5):
                if get_person_image(cand):
                    theme_entity = cand
                    logger.info("script_gen: герой ролика -> %r", cand)
                    break
        except Exception as e:  # noqa: BLE001 — визуал не роняет генерацию
            logger.warning("script_gen: разбор имён не удался: %s", e)

    enriched: list = []
    for sc in scenes:
        if not isinstance(sc, dict):
            enriched.append(sc)
            continue
        role = sc.get("role") or ""
        ctx: Optional[dict] = None

        if role in _PICK_ROLE_TO_INDEX:
            idx = _PICK_ROLE_TO_INDEX[role]
            if idx < len(items):
                ctx = _build_match_ctx(items[idx])
        elif role == "best_pick":
            src = best or (items[0] if items else None)
            # best (из fetch_week_results) не содержит match_name -> тогда None,
            # backgrounds уйдёт в generic по роли (goal celebration) — ок.
            if isinstance(src, dict) and src.get("match_name"):
                ctx = _build_match_ctx(src)
        elif role in _FIRST_ITEM_ROLES:
            if items:
                ctx = _build_match_ctx(items[0])
        # hook/outro_cta/takeaway/summary_metrics/point_*/quote_body -> ctx=None

        new_sc = dict(sc)
        new_sc["match_ctx"] = ctx  # None допустим (backgrounds это понимает)

        # bg_hint РОТИРУЕМ по сценам: один и тот же запрос на все сцены дал
        # бы однотипный фон подряд. len(enriched) = индекс текущей сцены
        # (заголовок цикла намеренно не трогаем — там рабочая логика ролей).
        if theme_bg_hint:
            # Хинтов обычно 2, сцен 3-5 -> при простом % третья сцена
            # получала запрос первой (job 27: сцены 0 и 2 обе ушли с
            # «football training sunrise»). Отдаём ВЕСЬ список со сдвигом:
            # каскад сам возьмёт первый доступный, а дедуп путей в
            # backgrounds не даст скачать один и тот же файл дважды.
            _i = len(enriched) % len(theme_bg_hint)
            new_sc["bg_hint"] = theme_bg_hint[_i:] + theme_bg_hint[:_i]
        # entity_hint кладём во ВСЕ сцены; backgrounds сам отдаст фото ОДНОЙ
        # из них — той, что важнее по роли (pick_entity_scene).
        if theme_entity:
            new_sc["entity_hint"] = theme_entity

        enriched.append(new_sc)
    return enriched


_HOME_SELECTIONS = {"п1", "1", "home", "w1"}
_AWAY_SELECTIONS = {"п2", "2", "away", "w2"}
_DRAW_SELECTIONS = {"x", "х", "ничья", "draw"}


def _team_for_hook(item) -> Optional[str]:
    """
    Читаемое имя команды для плейсхолдера {team} в хуке.

    selection_name хранит КОД исхода (П1/X/П2), а не команду. В тексте поста
    код выглядит как незаполненный шаблон, поэтому переводим его в имя через
    match_name. Ничья -> обе команды («Брест — Тулуза»): ставить одну из них
    было бы прямым враньём.
    """
    if not isinstance(item, dict):
        return None
    match_name = item.get("match_name") or ""
    home, away = parse_teams(match_name)
    sel = str(item.get("selection_name") or "").strip().lower()

    if home and away:
        if sel in _HOME_SELECTIONS:
            return home
        if sel in _AWAY_SELECTIONS:
            return away
        if sel in _DRAW_SELECTIONS:
            return f"{home} — {away}"
    if home:
        return home
    # Не код исхода и не разобранный матч -> берём selection как есть
    # (в тоталах/форах там осмысленный текст).
    raw = str(item.get("selection_name") or "").strip()
    if raw and raw.lower() not in (_HOME_SELECTIONS | _AWAY_SELECTIONS | _DRAW_SELECTIONS):
        return raw
    return match_name or None


def _hook_values(topic: dict) -> dict:
    """Карта подстановки плейсхолдеров хука из реальной структуры topic."""
    vals: dict[str, str] = {}
    if not isinstance(topic, dict):
        return vals

    items = topic.get("items") or []
    first = items[0] if items else {}
    summary = topic.get("summary") if isinstance(topic.get("summary"), dict) else {}
    best = topic.get("best") if isinstance(topic.get("best"), dict) else {}

    count = _first(topic, ("count",)) or _first(summary, ("total",))
    if count is not None:
        vals["count"] = str(count)

    edge = _first(first, ("edge_pct",)) or _first(best, ("edge_pct",)) or _first(summary, ("avg_edge_pct",))
    if edge is not None:
        vals["edge"] = str(edge)

    odd = _first(first, ("available_odd",)) or _first(best, ("available_odd",))
    if odd is not None:
        vals["odd"] = str(odd)

    # {team} — это НАЗВАНИЕ КОМАНДЫ, а не код исхода.
    # Прогон job 37 (Брест–Тулуза, прогноз на ничью): selection_name = "X"
    # в нотации 1X2, и хук ушёл в подпись как «Мы говорили про X. Вот что
    # вышло.» — подстановка сработала верно, а читается как сломанный бот.
    # Поэтому: П1 -> хозяева, П2 -> гости, X/ничья -> обе команды.
    team = _team_for_hook(first) or _team_for_hook(best)
    if team:
        vals["team"] = team

    number = _first(first, ("our_prob_pct",)) or _first(summary, ("winrate_pct",)) or _first(best, ("our_prob_pct",))
    if number is not None:
        vals["number"] = str(number)

    topic_hint = _first(topic, ("topic", "title", "topic_type"))
    if topic_hint is not None:
        vals["topic"] = str(topic_hint)

    return vals


def _render_hook_text(hook_text: str, topic: dict) -> str:
    """Подставляет плейсхолдеры реальными числами; незаполненные -> фолбэк билдера."""
    if not hook_text:
        return ""
    vals = _hook_values(topic)

    def _sub(m: re.Match) -> str:
        key = m.group(1)
        return vals.get(key, m.group(0))

    rendered = _PLACEHOLDER_RE.sub(_sub, hook_text)

    if _PLACEHOLDER_RE.search(rendered):
        logger.warning(
            "script_gen: хук '%s' содержит незаполненные плейсхолдеры -> фолбэк.",
            hook_text,
        )
        return ""
    return rendered


def _clean_hook(text) -> Optional[str]:
    """Хук без незакрытых плейсхолдеров. Последний рубеж перед БД:
    строка с "{team}" в подписи поста выглядит как сломанный робот."""
    if not text:
        return None
    t = str(text).strip()
    if not t or _PLACEHOLDER_RE.search(t):
        return None
    return t


def _extract_scene_fields(script_json: dict) -> tuple[Optional[str], list, Optional[str]]:
    """Достаёт title / scenes / cta_text из ответа LLM. Мягко к форме."""
    title = script_json.get("title")
    scenes = script_json.get("parsed", {}).get("scenes") or []
    cta = script_json.get("cta_text")
    if cta is None and isinstance(scenes, list) and scenes:
        last = scenes[-1]
        if isinstance(last, dict):
            cta = last.get("voiceover") or last.get("text") or last.get("cta")
    return title, scenes, cta


def generate_script(
    format_key: str,
    topic: dict,
    *,
    db=None,
    temperature: float = 0.8,
    dry_run: bool = False,
    exclude_style: Optional[str] = None,
    seed: Optional[int] = None,
) -> dict:
    """Главный вход Фазы 2.4."""
    fmt = get_format(format_key)
    scene_plan = fmt.get("scene_plan")

    # has_data решает, можно ли брать хук с плейсхолдерами {team}/{edge}/{odd}.
    # Опираться на непустой items НЕЛЬЗЯ: у RSS-новости items есть, а НАШИХ
    # цифр в ней нет — и хук уходил в публикацию с сырым "{team}".
    # Источник правды — uses_db_numbers формата.
    has_our_numbers = bool(fmt.get("uses_db_numbers"))
    has_data = has_our_numbers and bool(
        topic.get("items") or topic.get("summary") or topic.get("best")
    )

    variety = build_variety(
        format_key=format_key,
        exclude_style=exclude_style,
        has_data=has_data,
        seed=seed,
    )

    rendered_hook = _render_hook_text(variety.get("hook_text", ""), topic)
    variety_for_prompt = dict(variety)
    variety_for_prompt["hook_text"] = rendered_hook

    builder = get_prompt_builder(format_key)
    system_prompt, user_prompt = builder(topic, variety_for_prompt, scene_plan)

    if dry_run:
        return {
            "dry_run": True,
            "format": format_key,
            "hook_text": rendered_hook,
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "variety": variety,
            "scene_plan": scene_plan,
        }

    # --- живой путь: LLM + запись ---
    owns_session = db is None
    session = db or SessionLocal()
    try:
        script_json = call_llm(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=3000,
        )

        # ═══════════════════════════════════════════════════════════════
        # КОНТРОЛЬ КАЧЕСТВА: гвард + бюджет длины, ОДИН общий ретрай.
        #
        # Промпт — это просьба, и LLM её систематически нарушает: сползает
        # к рекламе сервиса, тянет латиницу из англоязычного источника,
        # выдумывает минуты и проценты. Проверки промптом недостаточно —
        # инфоцыганщина вернётся тихо и через неделю.
        #
        # Дефекты РАЗНОЙ тяжести, реакция разная:
        #   политика / латиница / выдуманные числа -> БРАК. После ретрая
        #     скрипт уходит в status='error', ролик не создаётся.
        #   превышение длины -> косметика. Пишем как есть: длинный ролик
        #     лучше отсутствующего.
        #
        # Для АВТОПИЛОТА это ключевое место: ролик уходит в Instagram и
        # YouTube без человека. Пропустить слот дешевле, чем опубликовать
        # рекламу под видом факта или соврать про счёт матча.
        # ═══════════════════════════════════════════════════════════════
        guard_report = None
        budget = _char_budget(fmt)

        if script_json is not None:
            guard_report = check_script(format_key, script_json, topic)
            got = _narration_chars(script_json.get("parsed", {}).get("scenes") or [])
            # Допуск 8%: перегенерация ради трёх лишних символов (440 при
            # лимите 437, прогон 28.08.2026) — это лишний вызов LLM и
            # удвоение расходов автопилота на пустом месте. Разница в
            # полсекунды озвучки на досматриваемость не влияет.
            too_long = got > int(budget * 1.08)

            if guard_report.needs_retry or too_long:
                if guard_report.needs_retry:
                    logger.warning("script_gen: %s гвард отклонил: %s",
                                   format_key, guard_report.summary())
                if too_long:
                    logger.warning("script_gen: %s длина %s симв. при лимите %s",
                                   format_key, got, budget)

                retry_prompt = user_prompt
                if guard_report.needs_retry:
                    retry_prompt += guard_report.retry_instruction(format_key)
                if too_long:
                    over = int((got - budget) * 100 / max(got, 1)) + 5
                    retry_prompt += (
                        f"\n\nДЛИНА: предыдущая версия — {got} символов при "
                        f"лимите {budget}. Сократи КАЖДУЮ сцену примерно на "
                        f"{over}%. Убери вводные слова и повторы. "
                        f"Смысл и структуру сохрани."
                    )

                retry = call_llm(
                    system_prompt=system_prompt,
                    user_prompt=retry_prompt,
                    temperature=max(0.3, temperature - 0.2),
                    max_tokens=3000,
                )
                if retry is not None and retry.get("parsed", {}).get("scenes"):
                    retry_report = check_script(format_key, retry, topic)
                    got2 = _narration_chars(retry.get("parsed", {}).get("scenes"))
                    logger.info("script_gen: ретрай %s -> ok=%s, длина %s->%s",
                                format_key, retry_report.ok, got, got2)
                    if guard_report.needs_retry and not retry_report.needs_retry:
                        script_json, guard_report = retry, retry_report
                    elif not guard_report.needs_retry and got2 < got:
                        script_json, guard_report = retry, retry_report
                    elif retry_report.needs_retry and guard_report.needs_retry:
                        # Обе бракованные: оставляем ту, где нарушений меньше —
                        # понятнее будет причина в error_message.
                        if len(retry_report.policy_violations) < len(
                                guard_report.policy_violations):
                            script_json, guard_report = retry, retry_report

        row = GeneratedScript(
            format=format_key,
            style=variety.get("style"),
            topic_type=topic.get("topic_type"),
            # Источник темы: у формата их теперь несколько (facts тянет
            # и банк, и The Knowledge) — без следа непонятно, откуда ролик.
            topic_ref=str(topic.get("_source") or topic.get("generated_at") or ""),
            variety=variety,
            source_data=topic,
            # ТОЛЬКО отрендеренный хук. Фолбэк на variety["hook_text"]
            # подставлял СЫРОЙ шаблон с "{team}" — и он уезжал в пост.
            # Если рендер не удался, хук возьмём из ответа LLM ниже.
            hook_text=rendered_hook or None,
        )

        if script_json is None:
            row.status = "error"
            row.error_message = "LLM вернул None (нет ключа/сеть/парсинг). Фолбэк без краша."
            logger.warning("script_gen: LLM=None для формата '%s' -> status=error.", format_key)
        else:
            title, scenes, cta = _extract_scene_fields(script_json)
            # === ВИЗУАЛ-АПГРЕЙД: обогащаем сцены match_ctx по роли (Блок 1.3) ===
            scenes = _enrich_scenes_with_ctx(scenes, topic)
            row.title = title
            # Хук от LLM — он написан под конкретную тему и плейсхолдеров
            # не содержит по определению.
            if not row.hook_text:
                llm_hook = _clean_hook(script_json.get("parsed", {}).get("hook_text"))
                if not llm_hook and isinstance(scenes, list) and scenes:
                    first = scenes[0]
                    if isinstance(first, dict) and first.get("role") == "hook":
                        llm_hook = _clean_hook(first.get("narration"))
                row.hook_text = llm_hook or None
            row.scenes = scenes
            row.cta_text = cta
            row.model = script_json.get("parsed", {}).get("_model")

            if not scenes:
                row.status = "error"
                row.error_message = "LLM-ответ без сцен (пустой scenes)."
            elif guard_report is not None and guard_report.needs_retry:
                # Брак пережил ретрай. На автопилоте это ушло бы в ленту
                # без ревью — значит не публикуем. Причина видна в админке.
                row.status = "error"
                row.error_message = (
                    f"Сценарий отклонён после перегенерации. {guard_report.summary()}"
                )
                logger.error("script_gen: %s ОТКЛОНЁН: %s",
                             format_key, guard_report.summary())
            else:
                row.status = "ready"
                # Роли влияют на ВИЗУАЛ (backgrounds выбирает фон по роли,
                # compose рисует оверлеи). Несовпадение не брак, но след
                # в логе нужен: иначе тихо поедет картинка.
                role_issues = check_scene_roles(scenes, scene_plan or [])
                if role_issues:
                    logger.warning("script_gen: %s роли сцен: %s",
                                   format_key, "; ".join(role_issues[:3]))

        session.add(row)
        session.commit()
        session.refresh(row)

        return {
            "id": row.id,
            "status": row.status,
            "format": row.format,
            "title": row.title,
            "hook_text": row.hook_text,
            "scenes_count": len(row.scenes) if row.scenes else 0,
            "error_message": row.error_message,
        }

    except Exception as e:
        session.rollback()
        logger.exception("script_gen: неожиданная ошибка для формата '%s': %s", format_key, e)
        raise
    finally:
        if owns_session:
            session.close()
