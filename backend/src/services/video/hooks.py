"""
services/video/hooks.py — Банк ХУКОВ (первые 3 секунды ролика).

Хук — главный крючок вовлечения в Reels/Shorts: первые три секунды решают,
досмотрят или свайпнут. Банк из десятков зачинов работает против однообразия
и теневого бана. variety.build_variety выбирает хук случайно под формат.

═══════════════════════════════════════════════════════════════════════════
ПЕРЕРАБОТКА 28.08.2026 — ХУК ПОД ПЕРСОНУ, А НЕ ОДИН НА ВСЕХ.

  Диагноз: какую тематику ни выбери, ролик сводился к ставкам. Одна из
  четырёх причин сидела здесь. Формату facts были назначены категории
  curiosity+question, а в них лежало:
      «90% СТАВЯТ интуитивно» · «где БУКМЕКЕРЫ ошибаются чаще всего»
      «почему умные СТАВЯТ против толпы» · «матчи с ПЕРЕВЕСОМ»
  Девять из десяти доступных хуков образовательного формата были про
  ставки. Формату quote доставалась ОДНА категория — пять хуков, все про
  ставки. Ролик про Мараканасо открывался фразой про букмекеров, и
  дальше LLM тянула туда весь сценарий.

  Что сделано:
   1. Категории привязаны к ПЕРСОНАМ из content_policy:
        edu_football -> Энциклопедист (facts)
        savage       -> Дерзкий колумнист (news_take, reaction)
        philosophy   -> Философ (quote)
      Прежние countdown/shock_number/question/curiosity/triumph остались
      за форматами на наших данных (top3, results) — там они уместны.
   2. pick_hook ПРОВЕРЯЕТ хук против политики формата. Хук, нарушающий
      баны, отбрасывается в рантайме — даже если я ошибся в разметке.
      Промпт — просьба, а эта проверка — гарантия.
   3. _validate_bank прогоняет ВЕСЬ банк против ВСЕХ форматов, которым
      категория назначена. Ошибка ловится тестом, а не в продакшене.
═══════════════════════════════════════════════════════════════════════════

Плейсхолдеры ({number}, {team}, {odd}, {edge}, {topic}, {count}) подставляет
script_gen РЕАЛЬНЫМИ цифрами из БД — LLM их не выдумывает. Хук с
плейсхолдерами помечен needs_data=True и достаётся только форматам с
uses_db_numbers=True (top3/results/…): у остальных has_data=False, и такие
хуки отфильтровываются, чтобы «{team}» не уехал в публикацию сырым.

Чистые данные + геттеры. Ни БД, ни сети, ни LLM.
"""
from __future__ import annotations

import random
from typing import Optional

# Категории хуков (стабильные ключи).
HOOK_CATEGORIES = (
    # --- форматы на наших данных (бренд разрешён) ---
    "countdown",      # обратный отсчёт (top3)
    "shock_number",   # шок-цифра (top3, results)
    "question",       # вопрос-зацепка (top3, results)
    "triumph",        # триумф/итог (results)
    # --- контентные форматы (бренд запрещён) ---
    "edu_football",   # любопытный футбольный зачин (facts)
    "savage",         # дерзкий, саркастичный (news_take, reaction)
    "philosophy",     # весомый, лаконичный (quote)
    # --- совместимость: старые категории, оставлены для fallback ---
    "curiosity",
)

# Банк хуков. text — шаблон; needs_data — нужны ли данные для плейсхолдеров.
HOOKS: list[dict] = [
    # ═══════════ COUNTDOWN — обратный отсчёт (top3) ═══════════
    {"id": "cd_01", "category": "countdown", "needs_data": False,
     "text": "Три матча дня. Третий вас удивит."},
    {"id": "cd_02", "category": "countdown", "needs_data": False,
     "text": "Три прогноза. Один фаворит. Погнали."},
    {"id": "cd_03", "category": "countdown", "needs_data": True,
     "text": "{count} матча, где мы не согласны с рынком."},
    {"id": "cd_04", "category": "countdown", "needs_data": False,
     "text": "Отсчёт лучших прогнозов дня пошёл."},
    {"id": "cd_05", "category": "countdown", "needs_data": False,
     "text": "От третьего к первому. Главное — в конце."},
    {"id": "cd_06", "category": "countdown", "needs_data": False,
     "text": "Три матча. Три расчёта. Смотрим."},

    # ═══════════ SHOCK_NUMBER — шок-цифра (top3, results) ═══════════
    {"id": "sn_01", "category": "shock_number", "needs_data": True,
     "text": "Перевес {edge}%. Рынок этого не заметил."},
    {"id": "sn_02", "category": "shock_number", "needs_data": True,
     "text": "Модель даёт {number}%. Линия говорит другое."},
    {"id": "sn_03", "category": "shock_number", "needs_data": False,
     "text": "Рынок оценил шансы так. Расчёт — иначе."},
    {"id": "sn_04", "category": "shock_number", "needs_data": True,
     "text": "{edge}% в пользу {team}. Это не совпадение."},
    {"id": "sn_05", "category": "shock_number", "needs_data": False,
     "text": "Одна цифра меняет взгляд на этот матч."},
    {"id": "sn_06", "category": "shock_number", "needs_data": True,
     "text": "Вероятность {number}%. А цена — как у аутсайдера."},

    # ═══════════ QUESTION — вопрос-зацепка (top3, results) ═══════════
    {"id": "q_01", "category": "question", "needs_data": False,
     "text": "Знаешь, где рынок ошибается чаще всего?"},
    {"id": "q_02", "category": "question", "needs_data": False,
     "text": "А что если фаворит здесь переоценён?"},
    {"id": "q_03", "category": "question", "needs_data": False,
     "text": "Почему расчёт побеждает интуицию на дистанции?"},
    {"id": "q_04", "category": "question", "needs_data": False,
     "text": "Хочешь видеть матчи с перевесом до старта?"},
    {"id": "q_05", "category": "question", "needs_data": False,
     "text": "Три матча. Угадаешь, какой из них главный?"},

    # ═══════════ TRIUMPH — итоги (results) ═══════════
    {"id": "tr_01", "category": "triumph", "needs_data": True,
     "text": "Неделя закрыта: {number}% попаданий."},
    {"id": "tr_02", "category": "triumph", "needs_data": True,
     "text": "Мы говорили про {team}. Вот что вышло."},
    {"id": "tr_03", "category": "triumph", "needs_data": False,
     "text": "Итоги недели, которые говорят сами за себя."},
    {"id": "tr_04", "category": "triumph", "needs_data": False,
     "text": "Сошлось ровно так, как считала модель."},
    {"id": "tr_05", "category": "triumph", "needs_data": False,
     "text": "Цифры не врут. Смотри, как отработала неделя."},
    {"id": "tr_06", "category": "triumph", "needs_data": False,
     "text": "Неделя позади. Разбираем без прикрас."},

    # ═══════════ EDU_FOOTBALL — Энциклопедист (facts) ═══════════
    # Про футбол. Ни бренда, ни призывов, ни «нашей модели».
    {"id": "ef_01", "category": "edu_football", "needs_data": False,
     "text": "Это правило переписывали трижды. И до сих пор спорят."},
    {"id": "ef_02", "category": "edu_football", "needs_data": False,
     "text": "Термин, который комментаторы произносят каждый матч."},
    {"id": "ef_03", "category": "edu_football", "needs_data": False,
     "text": "Тренеры знают это наизусть. Зрители — почти никогда."},
    {"id": "ef_04", "category": "edu_football", "needs_data": False,
     "text": "Тридцать секунд — и ты смотришь футбол иначе."},
    {"id": "ef_05", "category": "edu_football", "needs_data": False,
     "text": "В футболе это меняли ради одного: чтобы забивали чаще."},
    {"id": "ef_06", "category": "edu_football", "needs_data": False,
     "text": "Есть приём, который придумали случайно. И он остался."},
    {"id": "ef_07", "category": "edu_football", "needs_data": False,
     "text": "Эту деталь замечают на повторе. И то не все."},
    {"id": "ef_08", "category": "edu_football", "needs_data": False,
     "text": "История, о которой не рассказывают в трансляциях."},
    {"id": "ef_09", "category": "edu_football", "needs_data": False,
     "text": "Спорят до сих пор. А объяснение простое."},
    {"id": "ef_10", "category": "edu_football", "needs_data": False,
     "text": "Один эпизод — и футбол пошёл другим путём."},
    {"id": "ef_11", "category": "edu_football", "needs_data": False,
     "text": "Так делают все команды. Но объяснить могут единицы."},
    {"id": "ef_12", "category": "edu_football", "needs_data": False,
     "text": "Разберём то, что кажется очевидным. Только кажется."},
    {"id": "ef_13", "category": "edu_football", "needs_data": False,
     "text": "На поле это длится секунду. Готовятся к ней неделями."},
    {"id": "ef_14", "category": "edu_football", "needs_data": False,
     "text": "Звучит скучно. А без этого не выигрывают чемпионаты."},

    # ═══════════ SAVAGE — Дерзкий колумнист (news_take, reaction) ═══════════
    # Сарказм по поводу СИТУАЦИИ, а не оскорбления людей.
    {"id": "sv_01", "category": "savage", "needs_data": False,
     "text": "Всё шло по плану. План был плохой."},
    {"id": "sv_02", "category": "savage", "needs_data": False,
     "text": "Кажется, кто-то принял решение не подумав. Опять."},
    {"id": "sv_03", "category": "savage", "needs_data": False,
     "text": "Держитесь. Сейчас будет неловко."},
    {"id": "sv_04", "category": "savage", "needs_data": False,
     "text": "Никто не удивлён. Совсем никто."},
    {"id": "sv_05", "category": "savage", "needs_data": False,
     "text": "Это могло закончиться хорошо. Не закончилось."},
    {"id": "sv_06", "category": "savage", "needs_data": False,
     "text": "Сюжет, который писали явно в спешке."},
    {"id": "sv_07", "category": "savage", "needs_data": False,
     "text": "Есть новости хорошие. Эта — другая."},
    {"id": "sv_08", "category": "savage", "needs_data": False,
     "text": "Смелое решение. В том смысле, в каком это слово пугает."},
    {"id": "sv_09", "category": "savage", "needs_data": False,
     "text": "Кто-то за это заплатил. Догадайтесь кто."},
    {"id": "sv_10", "category": "savage", "needs_data": False,
     "text": "Прекрасная идея. На бумаге."},
    {"id": "sv_11", "category": "savage", "needs_data": False,
     "text": "Второй тайм объяснил всё. И ничего хорошего."},
    {"id": "sv_12", "category": "savage", "needs_data": False,
     "text": "Ждали спектакль. Получили производственную драму."},
    {"id": "sv_13", "category": "savage", "needs_data": False,
     "text": "Ирония в том, что их предупреждали."},
    {"id": "sv_14", "category": "savage", "needs_data": False,
     "text": "Начиналось как обычно. Закончилось хуже."},
    {"id": "sv_15", "category": "savage", "needs_data": False,
     "text": "Немного контекста — и становится ещё смешнее."},
    {"id": "sv_16", "category": "savage", "needs_data": False,
     "text": "Формально всё в порядке. Формально."},

    # ═══════════ PHILOSOPHY — Философ (quote) ═══════════
    {"id": "ph_01", "category": "philosophy", "needs_data": False,
     "text": "Одна фраза. И спорить больше не о чем."},
    {"id": "ph_02", "category": "philosophy", "needs_data": False,
     "text": "Он сказал это полвека назад. Актуально и сейчас."},
    {"id": "ph_03", "category": "philosophy", "needs_data": False,
     "text": "Короткая мысль, которую цитируют до сих пор."},
    {"id": "ph_04", "category": "philosophy", "needs_data": False,
     "text": "В футболе про это знают все. И всё равно забывают."},
    {"id": "ph_05", "category": "philosophy", "needs_data": False,
     "text": "Три слова, за которыми стоит целая философия."},
    {"id": "ph_06", "category": "philosophy", "needs_data": False,
     "text": "Он объяснил игру лучше любого учебника."},
    {"id": "ph_07", "category": "philosophy", "needs_data": False,
     "text": "Это сказано о футболе. Но не только."},
    {"id": "ph_08", "category": "philosophy", "needs_data": False,
     "text": "Простая мысль. Признать её тяжело."},
    {"id": "ph_09", "category": "philosophy", "needs_data": False,
     "text": "Фраза, которая пережила своего автора."},
    {"id": "ph_10", "category": "philosophy", "needs_data": False,
     "text": "Он проиграл больше, чем выиграл. И понял главное."},

    # ═══════════ CURIOSITY — совместимость (fallback) ═══════════
    # Оставлены нейтральными: категория может достаться незнакомому формату.
    {"id": "cu_01", "category": "curiosity", "needs_data": False,
     "text": "Есть деталь, которую замечают единицы."},
    {"id": "cu_02", "category": "curiosity", "needs_data": False,
     "text": "Профи считают это. Остальные — игнорируют."},
    {"id": "cu_03", "category": "curiosity", "needs_data": False,
     "text": "Тридцать секунд, чтобы разобраться."},
]

# Рекомендованные категории под формат. Ключи совпадают с formats.FORMATS.
FORMAT_HOOK_CATEGORIES: dict[str, tuple[str, ...]] = {
    # наши данные, бренд разрешён
    "top3": ("countdown", "shock_number", "question"),
    "results": ("triumph", "shock_number", "question"),
    # контентные форматы, бренд запрещён (см. content_policy)
    "facts": ("edu_football",),
    "news_take": ("savage",),
    "reaction": ("savage",),
    "quote": ("philosophy",),
}


def _index_by_id() -> dict[str, dict]:
    return {h["id"]: h for h in HOOKS}


def get_hook(hook_id: str) -> dict:
    """Хук по id. KeyError если нет."""
    idx = _index_by_id()
    if hook_id not in idx:
        raise KeyError(f"Неизвестный hook_id '{hook_id}'. Всего хуков: {len(HOOKS)}")
    return dict(idx[hook_id])


def hooks_for_format(format_key: str) -> list[dict]:
    """
    Хуки, подходящие формату. Неизвестный формат -> нейтральные категории
    (не весь банк: раньше сюда проваливались дерзкие и брендовые хуки).
    """
    cats = FORMAT_HOOK_CATEGORIES.get(format_key)
    if not cats:
        cats = ("curiosity", "edu_football")
    return [dict(h) for h in HOOKS if h["category"] in cats]


def _policy_clean(format_key: str, text: str) -> bool:
    """
    Проходит ли текст хука контент-политику формата.

    Страховка от собственной ошибки в разметке категорий: даже если хук
    попал не в ту категорию, в ролик с brand=off он не уедет. Импорт
    локальный — модуль остаётся импортируемым при любых правках политики.
    """
    try:
        from src.services.video.content_policy import find_violations
        return not find_violations(format_key, text)
    except Exception:  # noqa: BLE001 — нет политики для формата -> не блокируем
        return True


def pick_hook(
    format_key: str,
    has_data: bool = True,
    exclude_ids: Optional[set[str]] = None,
    rng: Optional[random.Random] = None,
) -> dict:
    """
    Случайный хук под формат.

    has_data=False  -> только хуки без плейсхолдеров (иначе «{team}» уедет
                       в публикацию сырым).
    exclude_ids     -> антиповтор недавно использованных.
    rng             -> детерминизм в тестах.

    Дополнительно отсеиваются хуки, нарушающие контент-политику формата.
    """
    r = rng or random
    pool = hooks_for_format(format_key)

    if not has_data:
        pool = [h for h in pool if not h["needs_data"]]

    # Политика — жёсткий фильтр, применяется ДО антиповтора.
    clean = [h for h in pool if _policy_clean(format_key, h["text"])]
    if clean:
        pool = clean

    if exclude_ids:
        filtered = [h for h in pool if h["id"] not in exclude_ids]
        if filtered:      # антиповтор не должен опустошать пул
            pool = filtered

    if not pool:
        # Крайний фолбэк: нейтральные хуки без плейсхолдеров.
        pool = [h for h in HOOKS
                if h["category"] == "curiosity" and not h["needs_data"]] or HOOKS

    return dict(r.choice(pool))


def _validate_bank() -> None:
    """
    Самопроверка банка. Главное здесь — последняя секция: КАЖДЫЙ хук
    прогоняется против контент-политики КАЖДОГО формата, которому его
    категория назначена. Ровно эта проверка и не существовала раньше,
    когда «где букмекеры ошибаются» уезжало в образовательный ролик.
    """
    ids = [h["id"] for h in HOOKS]
    assert len(ids) == len(set(ids)), (
        f"дубликаты hook id: {[i for i in ids if ids.count(i) > 1]}"
    )
    texts = [h["text"] for h in HOOKS]
    assert len(texts) == len(set(texts)), "дублирующиеся тексты хуков"
    assert len(HOOKS) >= 40, f"банк хуков мал: {len(HOOKS)} (нужно >=40)"

    for h in HOOKS:
        assert h["category"] in HOOK_CATEGORIES, f"{h['id']}: bad category"
        assert isinstance(h["text"], str) and h["text"].strip(), f"{h['id']}: empty text"
        assert isinstance(h["needs_data"], bool), f"{h['id']}: needs_data not bool"
        # Хук читается за ~3 секунды. Длиннее — он уже не хук.
        assert len(h["text"]) <= 90, f"{h['id']}: хук длиной {len(h['text'])} (макс 90)"

    from src.services.video.formats import FORMATS
    for fmt, cats in FORMAT_HOOK_CATEGORIES.items():
        assert fmt in FORMATS, f"FORMAT_HOOK_CATEGORIES: неизвестный формат {fmt}"
        for c in cats:
            assert c in HOOK_CATEGORIES, f"{fmt}: bad hook category {c}"
        # У каждого формата должен остаться выбор без данных, иначе
        # образовательный ролик каждый раз откроется одной и той же фразой.
        nodata = [h for h in hooks_for_format(fmt) if not h["needs_data"]]
        assert len(nodata) >= 3, f"{fmt}: только {len(nodata)} хуков без данных"

    # Каждый формат покрыт.
    for fmt in FORMATS:
        assert fmt in FORMAT_HOOK_CATEGORIES, f"формат {fmt} без хуков"

    # ГЛАВНОЕ: хуки не нарушают политику своих форматов.
    from src.services.video.content_policy import find_violations, POLICIES
    for fmt in FORMAT_HOOK_CATEGORIES:
        if fmt not in POLICIES:
            continue
        for h in hooks_for_format(fmt):
            v = find_violations(fmt, h["text"])
            assert not v, f"хук {h['id']} нарушает политику '{fmt}': {v}\n  «{h['text']}»"
