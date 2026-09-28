"""
services/video/content_policy.py — КОНТЕНТ-ПОЛИТИКА формата.

ЗАЧЕМ ЭТОТ МОДУЛЬ ПОЯВИЛСЯ:
  Диагноз (28.08.2026): какую тематику ни выбери, ролик сводился к
  «коэффициенты / ставки / наш сервис». Причина не в промптах, а в том,
  что источник и тон нигде не были ЗАФИКСИРОВАНЫ:
    - facts и quote сидели на одном банке, где 35 тем из 40 про беттинг;
    - роль outro_cta во всех форматах предписывала бренд-фразу вслух;
    - банк хуков не разделён: «где букмекеры ошибаются» уезжал в
      образовательный ролик.
  Промптом это не лечится: LLM сползает к предыдущему контексту.
  Нужен ДАННЫЙ контракт + машинная проверка результата.

РАЗДЕЛЕНИЕ ОТВЕТСТВЕННОСТИ (дополняет formats.py/styles.py/variety.py):
  - ФОРМАТ   = что за ролик, раскадровка, длительность (formats.py).
  - СТИЛЬ    = как выглядит (styles.py).
  - ПОЛИТИКА = о чём говорит, каким голосом, ЧТО ГОВОРИТЬ НЕЛЬЗЯ (этот файл).

ПОЧЕМУ ЗАПРЕТЫ ТРЁХУРОВНЕВЫЕ, А НЕ ОДНИМ СПИСКОМ:
  Слово «коэффициент» само по себе не инфоцыганщина. В образовательном
  ролике «как коэффициент превращается в вероятность» — это словарь, и
  запрещать его глупо. Инфоцыганщину делает СВЯЗКА: наша модель +
  подпишись + перевес на нашей стороне. Поэтому:
    brand  — имя сервиса и призывы (запрещено везде, где brand=off)
    promo  — «наш прогноз/наша модель/делай ставку/гарантия»
    market — рыночная лексика (коэффициент/букмекер/тотал/фора)
  facts получает brand+promo, но НЕ market: термины объяснять можно.
  quote/news_take/reaction получают все три: там рынку места нет.

Чистые данные + regex-проверка. Ни БД, ни сети, ни LLM. Импортируется где угодно.
"""
from __future__ import annotations

import re
from typing import Optional

# --- Справочники значений ---

BRAND_ON = "on"     # бренд можно называть вслух + CTA
BRAND_OFF = "off"   # бренд ТОЛЬКО водяным знаком и финальной карточкой

# Источник фактуры. Строка «канал:категория» — читается в topic_router.
SOURCE_DB = "db"                              # наши цифры из БД
SOURCE_RSS_NEWS = "rss:news"                  # инфоповод
SOURCE_RSS_GOSSIP = "rss:gossip"              # трансферные слухи
SOURCE_RSS_MATCH_REPORT = "rss:match_report"  # отчёт о матче
SOURCE_RSS_KNOWLEDGE = "rss:knowledge"        # Guardian The Knowledge и подобное
SOURCE_BANK_FOOTBALL = "bank:football"        # наш банк футбольных тем
SOURCE_BANK_QUOTES = "bank:quotes"            # наш банк верифицированных цитат

# Чем заканчивается ролик. outro_cta как КЛЮЧ РОЛИ остаётся (на него завязаны
# backgrounds/compose/subtitles), меняется его СМЫСЛ.
OUTRO_CTA = "cta"                # призыв + бренд-фраза
OUTRO_PUNCHLINE = "punchline"    # ударная финальная реплика, без бренда
OUTRO_INSIGHT = "insight"        # вывод-факт, без бренда
OUTRO_REFLECTION = "reflection"  # мысль на подумать, без бренда


# =====================================================================
# ПЕРСОНЫ. tone идёт ДОСЛОВНО в system-промпт формата.
# Разные персоны — главное оружие против «все ролики на один голос».
# =====================================================================
PERSONAS: dict[str, dict] = {
    "expert_analyst": {
        "key": "expert_analyst",
        "title": "Эксперт-аналитик",
        "humor": "dry_irony",
        "tone": (
            "Ты — аналитик, который считает вероятности и не любит громких слов. "
            "Говоришь уверенно и по делу, ирония сухая и редкая. Числа для тебя "
            "святы: ты их упаковываешь, а не придумываешь."
        ),
    },
    "encyclopedist": {
        "key": "encyclopedist",
        "title": "Энциклопедист",
        "humor": "light_irony",
        "tone": (
            "Ты — человек, который знает про футбол неприлично много и рассказывает "
            "это спокойно, как интересную историю за столом. Никакого пафоса и "
            "никаких призывов. Лёгкая ирония допустима: «это знают не все, а зря». "
            "Твоя валюта — любопытный факт, а не мотивация."
        ),
    },
    "savage_columnist": {
        "key": "savage_columnist",
        "title": "Дерзкий колумнист",
        "humor": "savage_british",
        "tone": (
            "Ты — колумнист с английским чувством юмора: сарказм, преувеличение "
            "до абсурда, невозмутимый тон при разгромной оценке. Ты не хамишь и не "
            "оскорбляешь людей — ты язвишь по поводу СИТУАЦИИ: решений клубов, "
            "трансферных слухов, самоуверенных заявлений, странных матчей. "
            "Твоя фишка — недосказанность: «всё шло по плану. План был плохой». "
            "Ты никогда ничего не продаёшь."
        ),
    },
    "philosopher": {
        "key": "philosopher",
        "title": "Философ",
        "humor": "none",
        "tone": (
            "Ты говоришь мало и весомо. Короткие фразы, паузы работают на смысл. "
            "Тема — характер, воля, поражения, цена решений в футболе. Без пафоса "
            "мотивационных курсов и без единого призыва что-либо сделать."
        ),
    },
}


# =====================================================================
# ЗАПРЕТЫ. (regex, человекочитаемая причина)
# Regex, а не список слов: нужны словоформы русского языка.
# =====================================================================
_BAN_BRAND: tuple[tuple[str, str], ...] = (
    (r"quantbet",                                  "название сервиса"),
    (r"квантбет",                                  "название сервиса"),
    (r"подпи(шись|шитесь|сывайся|сывайтесь)",      "призыв подписаться"),
    (r"вся\s+аналитика",                           "бренд-слоган"),
    (r"ссылк[аиу]\s+в\s+(шапке|описании|профиле)", "призыв перейти по ссылке"),
    (r"наш\w*\s+(сервис|канал|сайт|платформ)",     "упоминание нашего продукта"),
    (r"жми\s+(подписку|на\s+профиль)",             "призыв к действию"),
)

_BAN_PROMO: tuple[tuple[str, str], ...] = (
    (r"наш\w*\s+модел\w*",                    "ссылка на нашу модель"),
    (r"наш\w*\s+(прогноз\w*|алгоритм\w*)",    "ссылка на наши прогнозы"),
    (r"(делай|сделай|ставь|поставь|ставьте)\s+ставк", "призыв делать ставки"),
    (r"постав(ь|ить|им|ите)\s+на\b",          "призыв поставить на исход"),
    (r"(?<!не )гарантир\w*",                  "обещание гарантии"),
    (r"верняк\w*",                            "обещание верного исхода"),
    (r"беспроигрышн\w*",                      "обещание безрискованности"),
    (r"перевес\s+(на\s+)?наш\w*",             "продажа нашего перевеса"),
    (r"заработо?к\w*\s+на\s+(ставк|футбол)",  "обещание заработка"),
)

_BAN_MARKET: tuple[tuple[str, str], ...] = (
    (r"коэффициент\w*|коэф\b|кэф\w*",   "рыночная лексика: коэффициент"),
    (r"букмекер\w*|бк\b",               "рыночная лексика: букмекер"),
    (r"\bedge\b|\bvalue\b",             "рыночная лексика: edge/value"),
    # ТОЧНЫЕ словоформы рынка, без \w*: 'тотал\w*' ловил «ТОТАЛЬНЫЙ футбол» —
    # название тактической системы Михелса, а не ставку (проверка 28.08.2026).
    (r"\bтотал(а|ы|ов|е)?\b|\bфор[аыу]\b|гандикап\w*", "рыночная лексика: рынки"),
    (r"беттинг\w*|бетинг\w*",           "рыночная лексика: беттинг"),
    (r"ставк[аиуеоя]\w*|ставок\b",      "рыночная лексика: ставки"),
)

BAN_SETS: dict[str, tuple[tuple[str, str], ...]] = {
    "brand": _BAN_BRAND,
    "promo": _BAN_PROMO,
    "market": _BAN_MARKET,
}


# =====================================================================
# ПОЛИТИКИ ПО ФОРМАТАМ. Ключи совпадают с formats.FORMATS.
# =====================================================================
POLICIES: dict[str, dict] = {
    # --- Наши данные: здесь бренд УМЕСТЕН, это витрина сервиса ---
    "top3": {
        "key": "top3",
        "persona": "expert_analyst",
        "brand": BRAND_ON,
        "sources": (SOURCE_DB,),
        "bans": (),
        "outro": OUTRO_CTA,
        "voice_profile": "confident",
        "note": "Витрина модели. Единственный формат, где числа — главный герой.",
    },
    "results": {
        "key": "results",
        "persona": "expert_analyst",
        "brand": BRAND_ON,
        "sources": (SOURCE_DB,),
        "bans": (),
        "outro": OUTRO_CTA,
        "voice_profile": "energetic",
        "note": "Отчёт о нашей работе. Бренд обязателен — это и есть тема ролика.",
    },

    # --- Образование: футбол и термины, БЕЗ продажи ---
    "facts": {
        "key": "facts",
        "persona": "encyclopedist",
        # Основа — наш банк (поток), knowledge подмешивается как факт дня.
        "sources": (SOURCE_BANK_FOOTBALL, SOURCE_RSS_KNOWLEDGE),
        "brand": BRAND_OFF,
        # market НЕ забанен: объяснять термин без слова «коэффициент» нельзя.
        "bans": ("brand", "promo"),
        "outro": OUTRO_INSIGHT,
        "voice_profile": "calm",
        "note": "Термины, тактика, история, рекорды, курьёзы. Словарь, а не реклама.",
    },

    # --- Дерзкие форматы на чужом инфоповоде ---
    "news_take": {
        "key": "news_take",
        "persona": "savage_columnist",
        "sources": (SOURCE_RSS_NEWS, SOURCE_RSS_GOSSIP),
        "brand": BRAND_OFF,
        "bans": ("brand", "promo", "market"),
        "outro": OUTRO_PUNCHLINE,
        "voice_profile": "emotional",
        "note": "Сарказм по поводу инфоповода. Про ставки — ни слова.",
    },
    "reaction": {
        "key": "reaction",
        "persona": "savage_columnist",
        "sources": (SOURCE_RSS_MATCH_REPORT,),
        "brand": BRAND_OFF,
        "bans": ("brand", "promo", "market"),
        "outro": OUTRO_PUNCHLINE,
        "voice_profile": "emotional",
        "note": (
            "Разбор чужого матча со стороны. Прежняя связка «мы предсказали -> "
            "так и вышло» переехала в results: там она уместна, здесь она и "
            "делала формат рекламным."
        ),
    },

    # --- Цитаты ---
    "quote": {
        "key": "quote",
        "persona": "philosopher",
        "sources": (SOURCE_BANK_QUOTES,),
        "brand": BRAND_OFF,
        "bans": ("brand", "promo", "market"),
        "outro": OUTRO_REFLECTION,
        "voice_profile": "deep",
        "note": (
            "Цитата ОБЯЗАНА быть реальной и приходить из банка как ФАКТ. "
            "Разрешить LLM «придумать фразу в духе Фергюсона» = приписать "
            "живому человеку выдуманные слова. Это ложь того же класса, "
            "что выдуманный коэффициент."
        ),
    },
}


# =====================================================================
# Геттеры и проверка
# =====================================================================
def get_policy(format_key: str) -> dict:
    """Политика формата. KeyError с внятным текстом, если её нет."""
    if format_key not in POLICIES:
        raise KeyError(
            f"Нет контент-политики для формата '{format_key}'. "
            f"Доступны: {sorted(POLICIES.keys())}"
        )
    return dict(POLICIES[format_key])


def get_persona(format_key: str) -> dict:
    """Персона формата (tone идёт в system-промпт)."""
    return dict(PERSONAS[get_policy(format_key)["persona"]])


def brand_allowed(format_key: str) -> bool:
    """Можно ли называть сервис вслух в этом формате."""
    return get_policy(format_key)["brand"] == BRAND_ON


def banned_patterns(format_key: str) -> tuple[tuple[str, str], ...]:
    """Плоский список (regex, причина) для формата. Пустой = запретов нет."""
    out: list[tuple[str, str]] = []
    for set_name in get_policy(format_key)["bans"]:
        out.extend(BAN_SETS[set_name])
    return tuple(out)


def find_violations(format_key: str, *texts: Optional[str]) -> list[str]:
    """
    Ищет запрещённую для формата лексику. Возвращает список описаний
    (пустой = чисто). НЕ правит текст: подмена смысла хуже явной ошибки —
    вызывающий обязан перегенерировать или пометить скрипт ошибкой.

    Это и есть механизм, который держит политику. Промпт — просьба,
    а эта функция — проверка.
    """
    patterns = banned_patterns(format_key)
    if not patterns:
        return []
    blob = " ".join(t for t in texts if t).lower()
    if not blob.strip():
        return []
    found: list[str] = []
    seen: set[str] = set()
    for pattern, why in patterns:
        m = re.search(pattern, blob, flags=re.IGNORECASE)
        if m and why not in seen:
            seen.add(why)
            found.append(f"{why}: «{m.group(0).strip()}»")
    return found


# Латиница в озвучке: диктор её не прочитает по-русски, а с EN-источников
# она протекает регулярно («Dom Ballard забил бэкхилом»). Проверяется
# отдельно от банов — это дефект перевода, а не нарушение политики.
_LATIN_RUN = re.compile(r"[A-Za-z]{3,}")


def find_latin_in_narration(*texts: Optional[str]) -> list[str]:
    """Латинские слова в тексте для озвучки. Пустой список = чисто."""
    found: list[str] = []
    for t in texts:
        if not t:
            continue
        for m in _LATIN_RUN.finditer(str(t)):
            w = m.group(0)
            if w.lower() not in ("var", "xg", "fifa", "uefa") and w not in found:
                found.append(w)
    return found


def _validate() -> None:
    """
    Самопроверка: политика есть у каждого формата, ссылки валидны,
    собственные запреты не противоречат собственным персонам.
    """
    from src.services.video.formats import FORMATS

    for fk in FORMATS:
        assert fk in POLICIES, f"нет контент-политики для формата '{fk}'"
    for fk, p in POLICIES.items():
        assert fk in FORMATS, f"политика ссылается на неизвестный формат '{fk}'"
        assert p["key"] == fk, f"key-рассинхрон в политике {fk}"
        assert p["persona"] in PERSONAS, f"{fk}: неизвестная персона {p['persona']}"
        assert p["brand"] in (BRAND_ON, BRAND_OFF), f"{fk}: bad brand"
        assert p["sources"], f"{fk}: пустой список источников"
        for s in p["sources"]:
            assert ":" in s or s == SOURCE_DB, f"{fk}: bad source '{s}'"
        for b in p["bans"]:
            assert b in BAN_SETS, f"{fk}: неизвестный набор запретов '{b}'"
        assert p["outro"] in (OUTRO_CTA, OUTRO_PUNCHLINE, OUTRO_INSIGHT,
                             OUTRO_REFLECTION), f"{fk}: bad outro"
        # Логика: бренд разрешён <=> outro=cta. Рассинхрон = дыра в политике.
        assert (p["brand"] == BRAND_ON) == (p["outro"] == OUTRO_CTA), \
            f"{fk}: brand={p['brand']} не согласован с outro={p['outro']}"
        # brand=off обязан банить хотя бы brand-набор.
        if p["brand"] == BRAND_OFF:
            assert "brand" in p["bans"], f"{fk}: brand=off, но brand-запреты не включены"

    # Regex компилируются.
    for name, rules in BAN_SETS.items():
        for pattern, why in rules:
            re.compile(pattern)
            assert why, f"{name}: пустая причина для '{pattern}'"
