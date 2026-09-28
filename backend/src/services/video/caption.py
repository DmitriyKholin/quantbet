"""
services/video/caption.py — тексты публикации (Фаза 8.2).

ЧИСТЫЙ модуль: без БД, без сети, без файлового I/O. На вход — простые
значения, на выход — готовые строки. Тестируется офлайн одной командой.

ПОЧЕМУ ДВЕ ФУНКЦИИ, А НЕ ОДНА С ФЛАГОМ: требования платформ расходятся
принципиально, а не косметически.
    Instagram Reels : title НЕТ; caption <= 2200; хештеги ВНУТРИ caption;
                      ссылки НЕ кликабельны -> "ссылка в шапке".
    YouTube Shorts  : title ОБЯЗАТЕЛЕН и <= 100; description <= 5000;
                      теги — ОТДЕЛЬНОЕ поле без '#'; ссылки кликабельны;
                      #Shorts в описании -> YouTube классифицирует формат.

ЧТО ЗАШИТО НАМЕРЕННО (не полагаемся на память человека):
  1. Музыкальная атрибуция подставляется АВТОМАТИЧЕСКИ из job.music_attribution.
     Забыть её = Content ID claim на ролик. Плюс дописываем URL лицензии:
     CC BY 4.0 требует автора + название + ССЫЛКУ на лицензию.
  2. Дисклеймер в каждом посте — но БЕЗ возрастной метки: она
     читается алгоритмами как gambling-маркер и режет охват. Тематика — прогнозы на спорт; Meta и
     YouTube модерируют её жёстко, теневой бан обнуляет всю видео-фабрику.
  3. check_compliance() — авто-проверка на стоп-слова (гарантии дохода,
     названия букмекеров, призывы делать ставки). Возвращает список
     нарушений; публикация в DRY-RUN на нём споткнётся, а не в проде.

РОТАЦИЯ ХЕШТЕГОВ детерминированная: Random(job_id). Одинаковый набор во
всех постах = маркер спама у обеих платформ; полный рандом = невозможно
воспроизвести при отладке. Random(job_id) даёт и разнообразие, и повтор.
"""
from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import Any, Optional

# --- лимиты платформ (жёсткие, из документации) ---
YT_TITLE_MAX = 100
# В мобильной выдаче и на карточке Shorts видно ~60 символов, дальше «…».
# Класть смысл за этот предел = терять клик: заголовок обрежется на середине.
YT_TITLE_DISPLAY = 60
# Порог перевеса для заголовка. «Перевес 3%» обещает конкретику, которой
# почти нет — такой заголовок слабее нейтрального. Цифру ставим, только
# когда она сама по себе аргумент.
_MIN_EDGE_FOR_TITLE = 7
YT_DESCRIPTION_MAX = 5000
YT_TAGS_MAX = 15          # мягкий само-лимит: YT разрешает больше, но >15 бесполезно
IG_CAPTION_MAX = 2200
IG_HASHTAGS_MAX = 8       # плотное облако тегов Reels не любит;
                          # 8 покрывает слои broad/format/niche

SITE_URL = "https://quantbet.ru"

# --- UTM-разметка -----------------------------------------------------
# Без меток мы не знаем, приносят ли ролики трафик и КАКОЙ формат работает:
# в Метрике всё сливалось в "прямые заходы". Разметка отвечает на вопрос
# "что снимать больше" фактами, а не ощущениями.
#   utm_campaign = формат (top3/facts/...) -> какой формат приводит людей
#   utm_content  = job<id>                 -> какой конкретный ролик выстрелил
# Яндекс.Метрика (стоит в layout.tsx) разбирает utm_* сама, донастройки не нужно.


def build_site_url(
    *,
    source: str,
    medium: str,
    fmt: Optional[str] = None,
    job_id: Optional[int] = None,
) -> str:
    """
    URL сайта с UTM-метками. Только для мест, где ссылка КЛИКАБЕЛЬНА
    (описание YouTube). В Instagram подписи ссылки не кликабельны, и длинный
    URL с метками там бесполезен — см. build_instagram_caption.
    """
    params = [f"utm_source={source}", f"utm_medium={medium}"]
    if fmt:
        params.append(f"utm_campaign={fmt}")
    if job_id is not None:
        params.append(f"utm_content=job{job_id}")
    return f"{SITE_URL}/?" + "&".join(params)
CC_BY_URL = "http://creativecommons.org/licenses/by/4.0/"

# ДИСКЛЕЙМЕР ПРИВЯЗАН К ФОРМАТУ (28.08.2026).
#
# Раньше «информационный материал» стояло в описании КАЖДОГО ролика, включая
# видео про историю футбола и цитаты тренеров. Мы добровольно клали в
# описание безобидного контента флаг ограниченной категории — и площадка
# честно ограничивала распространение. Сравнение: канал про океан с нуля
# набрал 1300 просмотров, наш ролик — 4.
#
# Дисклеймер нужен там, где действительно есть прогнозы и коэффициенты
# (top3, results). Ролику про Кройфа дисклеймировать нечего: в нём нет ни
# ставки, ни коэффициента, ни призыва. Юридически это корректно —
# предупреждение относится к предмету материала, а не к названию сервиса.
_GAMBLING_FORMATS = {"top3", "results"}

DISCLAIMER_SHORT = "Аналитика и статистика, а не призыв к участию в азартных играх."
DISCLAIMER_FULL = (
    "Материал носит информационный характер и представляет собой "
    "статистическую аналитику спортивных событий. Не является призывом к "
    "участию в азартных играх и не гарантирует какой-либо результат."
)

# --- хештеги: пулы. core идёт всегда, остальное ротируется ---
# Брендовый тег #quantbet ушёл из обязательных: его никто не ищет,
# а место в наборе он занимал в каждом посте. Ядро — тематическое.
_TAGS_CORE = ["футбол", "аналитика", "статистика"]

_TAGS_BY_FORMAT = {
    "top3": ["прогнознафутбол", "статистика", "аналитикафутбола",
             "футбольнаястатистика", "разборматча", "football", "footballstats"],
    "facts": ["футбольныефакты", "интересныефакты", "историяфутбола",
              "тактика", "правилафутбола", "footballfacts", "footballhistory"],
    "results": ["результаты", "итогитура", "разборматча", "статистика",
                "футбольнаяаналитика", "footballresults", "matchreview"],
    # Тематики, добавленные в Фазе 11. Раньше словарь вообще не срабатывал:
    # job.format был 'reel' (соотношение сторон), такого ключа тут нет, и в
    # посты уходили только общие теги. С переходом format=тематика — работает.
    "news_take": ["новостифутбола", "футбольныеновости", "трансферы",
                  "обзорновостей", "футбольныйразбор", "footballnews",
                  "transfernews", "soccernews"],
    # Лиги здесь НЕТ намеренно: статические «апл»/«премьерлига» уезжали
    # на матч Лиги 1. Реальная лига добавляется из source_data (_league_tag).
    "reaction": ["разборматча", "итогиматча", "футбольныйобзор",
                 "matchreaction", "footballanalysis"],
    # Формат стал банком РЕАЛЬНЫХ футбольных цитат (Кройф, Шенкли,
    # Хербергер), а не мотивацией про дисциплину в ставках.
    "quote": ["цитаты", "футбольныецитаты", "легендыфутбола", "философияигры",
              "историяфутбола", "footballquotes", "footballlegends"],
}
# Названий лиг здесь НЕТ: добор из этого пула возвращал «апл»/«премьерлига»
# на матч Лиги 1 даже после чистки тематических пулов. Лига приходит только
# из реальных данных матча (_league_tag).
_TAGS_GENERIC = ["спорт", "quantbet", "футбол2026",
                 "soccer", "football", "sportanalytics", "datascience"]

# Хэштеги слоями. Только миллионники = пост тонет за секунды; только узкие =
# почти нет охвата. Рабочая схема — смесь: широкие дают трафик, узкие дают
# шанс закрепиться в топе своей ниши.
_TAGS_BROAD = ["футбол", "спорт", "football", "soccer"]
# РАЗДЕЛЕНО 28.08.2026. «valuebetting» — прямой гемблинг-термин, и ротация
# могла поставить его на ролик про цитату Кройфа, где ставок нет вовсе.
# Классификатор площадки читает теги: мы своими руками относили безобидное
# видео к ограниченной категории и теряли охват.
_TAGS_NICHE = ["футбольнаяаналитика", "спортивнаяаналитика", "матстатистика",
               "разборматчей", "футбольныецифры",
               "footballdata", "expectedgoals", "xg"]

# Теги, допустимые ТОЛЬКО у форматов про наши прогнозы (brand=on).
_TAGS_NICHE_BETTING = ["valuebetting", "прогнозынафутбол", "спортпрогнозы"]

# Вопрос в конце подписи. Комментарий — более «дорогое» действие, чем лайк,
# и площадки учитывают его в ранжировании. Прямой вопрос заметно повышает
# шанс, что человек напишет, хотя гарантий тут никто дать не может.
_QUESTIONS = {
    "top3": "Какой из трёх взял бы ты? Пиши номер в комментариях 👇",
    "facts": "Знал об этом? Отметь того, кто спорит 👇",
    "results": "Сошлось с твоими ожиданиями? Расскажи в комментариях 👇",
    "news_take": "Твоя версия? Пиши в комментариях 👇",
    "reaction": "Твой разбор этого матча? Пиши 👇",
    "quote": "Работает у тебя? Напиши 👇",
}
_QUESTION_DEFAULT = "Что думаешь? Пиши в комментариях 👇"

# CTA под тематику. «Сохрани» и «отправь» — сигналы вовлечения не слабее
# лайка, но просить их надо к месту: сохраняют то, к чему вернутся.
_CTA_BY_FORMAT = {
    "top3": "Сохрани, чтобы вечером сверить 🔖",
    "facts": "Отправь другу, который спорит 📨",
    "results": "Сохрани разбор 🔖",
    "news_take": "Подпишись, чтобы не пропустить разбор",
    "reaction": "Подпишись — разбираем каждый тур",
    "quote": "Сохрани, если про тебя 🔖",
}

# --- комплаенс: стоп-паттерны. Regex, чтобы ловить словоформы ---
_COMPLIANCE_RULES = (
    # (?<!не ) — «не гарантирует» в НАШЕМ дисклеймере безопасно,
    # а «гарантируем проход» в тексте от LLM — нет.
    (r"(?<!не )гарантир\w*",    "обещание гарантии"),
    (r"беспроигрышн\w*",        "обещание безрискованности"),
    (r"100\s*%\s*(проход|побед|точн)", "обещание 100% результата"),
    (r"инсайд\w*",              "намёк на инсайдерскую информацию"),
    (r"верн(ая|ый|ое)\s+ставк", "призыв к ставке"),
    (r"(делай|сделай|ставь)\s+ставк", "прямой призыв делать ставки"),
    (r"заработо?к\w*\s+на\s+ставк", "обещание заработка"),
    (r"\b(1xbet|фонбет|winline|betcity|марафон|париматч|olimp|leon)\b",
     "название букмекера"),
    (r"halal|казино|casino", "смежная запрещённая тематика"),
    # Последний предохранитель: незаполненный плейсхолдер шаблона. Такой
    # текст в посте читается как техническая ошибка и бьёт по доверию.
    (r"\{[a-z_]+\}", "незаполненный плейсхолдер шаблона"),
    # "Готов поставить на X?" — призыв к ставке, который прежний паттерн
    # (ставь/сделай ставку) не ловил из-за другой словоформы.
    (r"постав(ь|ить|им|ите)\s+на\b", "призыв поставить на исход"),
)


@dataclass
class CaptionBundle:
    """Готовые тексты для обеих платформ + результат проверки."""
    yt_title: str = ""
    yt_description: str = ""
    yt_tags: list = field(default_factory=list)
    ig_caption: str = ""
    violations: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.violations


# =====================================================================
# helpers
# =====================================================================
def _clean(text: Optional[str]) -> str:
    """Схлопывает пробелы/переводы строк, срезает края."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def _truncate(text: str, limit: int) -> str:
    """Обрезка по границе слова с многоточием. Пустой вход -> ''."""
    text = _clean(text)
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    sp = cut.rfind(" ")
    if sp > limit * 0.6:          # не рубим слишком коротко
        cut = cut[:sp]
    return cut.rstrip(" ,.;:—-") + "…"


# Рыночная лексика: если встретилась — строка про ставку, а не про матч.
_MARKET_TOKENS = re.compile(r"(кэф\w*|коэф\w*|edge|value|тотал|фора)", re.IGNORECASE)
_DECIMAL = re.compile(r"\d+[.,]\d+")
_ANY_DIGIT = re.compile(r"\d")


_STUB_LABELS = {
    "прогноз", "ставка", "выбор", "итог", "результат", "рынок",
    "коэффициент", "исход", "матч", "вывод",
}


def _strip_market_data(line: str) -> str:
    """
    Оставляет название матча/тезис, убирая коэффициенты, edge и проценты.

      "Реал — Барса: П1, 2.1, 7.4% value"        -> "Реал — Барса"
      "Athletic - Sevilla: П2 (5.07), Edge 17.8%" -> "Athletic - Sevilla"
      "П2 | Кэф 3.85 | Edge 3.8%"                 -> ""   (нечего оставить)
      "Ловушка фаворита"                          -> без изменений

    Пустая строка на выходе = строку не публикуем. Лучше короткое описание,
    чем текст, который автомодерация прочитает как betting tip.
    """
    line = _clean(line)
    if not line:
        return ""

    # Рыночная часть почти всегда справа от двоеточия
    if ":" in line:
        head, tail = line.split(":", 1)
        if _ANY_DIGIT.search(tail) or _MARKET_TOKENS.search(tail):
            head = _clean(head)
            # Голая метка без содержания («Прогноз», «Ставка») — мусор:
            # в job 37 из «Прогноз: П2 (4.13), Edge 13.2%» в описание
            # уехало ровно «• Прогноз». Читателю это ничего не говорит.
            if head.lower().rstrip(":") in _STUB_LABELS:
                return ""
            if len(head) >= 4 and not _ANY_DIGIT.search(head):
                return head
            return ""
        return line

    # Без двоеточия: строка целиком про рынок -> выбрасываем
    if _MARKET_TOKENS.search(line) or _DECIMAL.search(line) or "%" in line:
        return ""
    return line


def _scene_lines(scenes: Any, *, max_lines: int = 3, sanitize: bool = True) -> list:
    """
    Тело описания из сцен. Берём on_screen (короткий, уже «плакатный»),
    падаем на narration. Хук и outro пропускаем — они идут отдельными блоками.

    scenes приходит из jsonb: список dict'ов с role/narration/on_screen.
    Любой другой формат -> пустой список (не падаем).
    """
    if not isinstance(scenes, (list, tuple)):
        return []
    out: list = []
    for sc in scenes:
        if not isinstance(sc, dict):
            continue
        if sc.get("role") in ("hook", "outro_cta"):
            continue
        line = _clean(sc.get("on_screen")) or _clean(sc.get("narration"))
        if sanitize:
            line = _strip_market_data(line)
        if line and line not in out:
            out.append(_truncate(line, 120))
        if len(out) >= max_lines:
            break
    return out


def _disclaimer_for(fmt: Optional[str], *, full: bool) -> str:
    """
    Дисклеймер по формату. Для контентных форматов — пустая строка:
    предупреждать не о чем, а лишнее упоминание азартных игр режет охват.
    """
    if (fmt or "").lower() in _GAMBLING_FORMATS:
        return DISCLAIMER_FULL if full else DISCLAIMER_SHORT
    return ""


def _music_block(music_attribution: Optional[str]) -> str:
    """
    Атрибуция + URL лицензии. CC BY 4.0 требует ссылку на лицензию,
    а в БД лежит строка без неё — дописываем здесь, БД не трогаем.
    """
    attr = _clean(music_attribution)
    if not attr:
        return ""
    if "creativecommons.org" not in attr:
        attr = f"{attr} {CC_BY_URL}"
    return attr


_LEAGUE_CODE_TAGS = {
    "epl": "апл", "soccer_epl": "апл",
    "la_liga": "лалига", "spain_la_liga": "лалига", "primera": "лалига",
    "serie_a": "серияа", "italy_serie_a": "серияа",
    "bundesliga": "бундеслига", "germany_bundesliga": "бундеслига",
    "ligue_one": "лига1", "ligue_1": "лига1", "france_ligue": "лига1",
    "eredivisie": "эредивизи", "netherlands_eredivisie": "эредивизи",
    "primeira": "чемпионатпортугалии", "portugal_primeira": "чемпионатпортугалии",
    "efl_champ": "чемпионшип", "championship": "чемпионшип",
    "uefa_champs_league": "лигачемпионов", "ucl": "лигачемпионов",
    "brazil_campeonato": "бразилия",
    "fifa_world_cup": "чемпионатмира",
    "uefa_euro": "чемпионатевропы",
}

_LEAGUE_TAGS = {
    "premier league": "апл",
    "primera division": "лалига",
    "la liga": "лалига",
    "serie a": "серияа",
    "bundesliga": "бундеслига",
    "ligue 1": "лига1",
    "ligue one": "лига1",
    "french ligue 1": "лига1",
    "eredivisie": "эредивизи",
    "primeira liga": "чемпионатпортугалии",
    "championship": "чемпионшип",
    "uefa champions league": "лигачемпионов",
    "campeonato brasileiro série a": "бразилия",
    "fifa world cup": "чемпионатмира",
    "european championship": "чемпионатевропы",
}


def _league_tag(source_data: Any) -> Optional[str]:
    """
    Хэштег реальной лиги матча. None, если лига неизвестна.

    Ключ с лигой в source_data называется по-разному в зависимости от
    источника темы, поэтому ищем ЛЮБОЙ ключ с "league" в имени — сначала
    в items[0], потом на уровне темы. Понимаем и полное название
    ("Premier League"), и код ("EPL", "soccer_epl").

    Статически лигу задавать нельзя: в пуле reaction лежали «апл» и
    «премьерлига», и они уходили на матч Лиги 1.
    """
    if not isinstance(source_data, dict):
        return None

    items = source_data.get("items") or []
    first = items[0] if items and isinstance(items[0], dict) else {}

    candidates = []
    for src in (first, source_data):
        if not isinstance(src, dict):
            continue
        for k, v in src.items():
            if "league" in k.lower() and isinstance(v, str) and v.strip():
                candidates.append(v.strip().lower())

    for raw in candidates:
        if raw in _LEAGUE_TAGS:
            return _LEAGUE_TAGS[raw]
        if raw in _LEAGUE_CODE_TAGS:
            return _LEAGUE_CODE_TAGS[raw]
        # коды вида "soccer_france_ligue_one" -> ищем подстроку
        for code, tag in _LEAGUE_CODE_TAGS.items():
            if code in raw:
                return tag
    return None

def _edge_value(source_data: Any) -> Optional[int]:
    """Перевес сильнейшего пика, округлённый до целого. None если нет."""
    if not isinstance(source_data, dict):
        return None
    items = source_data.get("items") or []
    first = items[0] if items and isinstance(items[0], dict) else {}
    raw = first.get("edge_pct")
    if raw is None and isinstance(source_data.get("best"), dict):
        raw = source_data["best"].get("edge_pct")
    try:
        val = round(float(raw))
    except (TypeError, ValueError):
        return None
    return val if val > 0 else None


def build_hashtags(fmt: Optional[str], job_id: int, *, count: int,
                   league: Optional[str] = None) -> list:
    """
    Детерминированный набор хештегов: core + ротация из пулов.
    Один и тот же job_id всегда даёт один и тот же набор (воспроизводимость),
    но разные джобы получают разные наборы (анти-спам).
    """
    rnd = random.Random(int(job_id) or 0)
    tags = list(_TAGS_CORE)
    # Лига идёт сразу за ядром: это самый релевантный тег из всех, и он
    # обязан попасть даже в короткий набор Reels.
    if league and league not in tags:
        tags.append(league)
    seen = set(tags)

    def _take(pool: list, n: int) -> None:
        avail = [t for t in pool if t not in seen]
        for t in rnd.sample(avail, min(n, len(avail))):
            seen.add(t)
            tags.append(t)

    # Пропорция слоёв: широкие (охват) -> тематические (релевантность)
    # -> нишевые (шанс закрепиться в топе категории).
    _take(_TAGS_BROAD, max(1, count // 6))
    _take(_TAGS_BY_FORMAT.get((fmt or "").lower(), []), max(1, count // 2))
    _take(_TAGS_NICHE, max(1, count // 4))
    # Беттинг-теги — только форматам про прогнозы. На ролике о футбольной
    # истории они выглядят не по теме И относят его к ограниченной категории.
    if (fmt or "").lower() in _GAMBLING_FORMATS:
        _take(_TAGS_NICHE_BETTING, 2)
    _take(_TAGS_GENERIC, count)          # добор до нужного числа
    return tags[:count]


def check_compliance(*texts: str) -> list:
    """
    Ищет формулировки, за которые Meta/YouTube выдают ограничения.
    Возвращает список описаний нарушений (пустой = чисто).

    НЕ правит текст автоматически: подмена смысла хуже явной ошибки.
    Публикация должна остановиться и показать проблему человеку.
    """
    blob = " ".join(t for t in texts if t).lower()
    found = []
    for pattern, why in _COMPLIANCE_RULES:
        m = re.search(pattern, blob, flags=re.IGNORECASE)
        if m:
            found.append(f"{why}: «{m.group(0)}»")
    return found


# =====================================================================
# Instagram Reels
# =====================================================================
def build_instagram_caption(
    *,
    job_id: int,
    source_data: Any = None,
    fmt: Optional[str] = None,
    title: Optional[str] = None,
    hook_text: Optional[str] = None,
    cta_text: Optional[str] = None,
    scenes: Any = None,
    music_attribution: Optional[str] = None,
) -> str:
    """Caption для Reels. Ссылки в IG не кликабельны -> ведём в шапку профиля."""
    # Хук идёт ПЕРВОЙ строкой поста. Коэффициент в нём — прямой маркер
    # беттинг-контента для автомодерации Meta. В самом видео хук остаётся,
    # но в тексте публикации рыночные данные вырезаем, как и в сценах.
    head = _strip_market_data(_clean(hook_text)) or _clean(title) or "Аналитика матчей"
    body = _scene_lines(scenes)
    cta = _clean(cta_text) or "Вся аналитика — на QuantBet"

    # Instagram сворачивает подпись примерно на 125 символах. Всё, что ниже,
    # видит меньшинство — поэтому домен идёт ВТОРОЙ строкой, сразу за хуком.
    # Хук остаётся первым: именно он останавливает скролл.
    parts = [f"{head}\n📊 quantbet.ru"]
    if body:
        parts.append("\n".join(f"• {b}" for b in body))
    # Домен упоминаем ТЕКСТОМ, без схемы http(s): в Instagram ссылка в
    # подписи всё равно не кликабельна, а полный URL в посте про спортивную
    # аналитику — лишний повод для автомодерации. Рабочая ссылка живёт в bio.
    parts.append(_QUESTIONS.get((fmt or "").lower(), _QUESTION_DEFAULT))
    extra = _CTA_BY_FORMAT.get((fmt or "").lower())
    tail = f"{cta}\n{extra}" if extra else cta
    parts.append(f"{tail}\nСсылка в шапке профиля 👆")
    disc = _disclaimer_for(fmt, full=False)
    if disc:
        parts.append(disc)

    music = _music_block(music_attribution)
    if music:
        parts.append(music)

    tags = build_hashtags(fmt, job_id, count=IG_HASHTAGS_MAX,
                          league=_league_tag(source_data))
    parts.append(" ".join(f"#{t}" for t in tags))

    caption = "\n\n".join(p for p in parts if p)
    if len(caption) > IG_CAPTION_MAX:
        # режем ТЕЛО, а не хвост: атрибуция и дисклеймер обязаны выжить
        overflow = len(caption) - IG_CAPTION_MAX
        if body:
            joined = "\n".join(f"• {b}" for b in body)
            parts[1] = _truncate(joined, max(0, len(joined) - overflow - 1))
            caption = "\n\n".join(p for p in parts if p)
        caption = caption[:IG_CAPTION_MAX]
    return caption


# =====================================================================
# YouTube Shorts
# =====================================================================
def build_youtube_title(title: Optional[str], hook_text: Optional[str],
                        source_data: Any = None) -> str:
    """
    title обязателен и <= 100. Fallback: хук -> дефолт.

    ЦИФРА ПЕРЕВЕСА ИДЁТ В НАЧАЛО. Расчётный перевес — единственное, чего нет
    у каналов-репостеров, и в заголовке он работает как обещание конкретики:
    «Перевес 13% — Брест против Тулузы» вместо нейтрального описания. Само
    название матча берём из title LLM — он пишет его по-русски, поэтому
    латинские «Stade Brestois 29» в заголовок не попадают.
    """
    t = _clean(title) or _clean(hook_text) or "Футбольная аналитика QuantBet"
    edge = _edge_value(source_data)
    if edge and edge >= _MIN_EDGE_FOR_TITLE:
        prefixed = f"Перевес {edge}% — {t}"
        # Ставим цифру, только если строка целиком влезает в видимую часть:
        # обрезанный на полуслове заголовок хуже нейтрального, но полного.
        if len(prefixed) <= YT_TITLE_DISPLAY:
            return prefixed
        short = _truncate(t, YT_TITLE_DISPLAY - len(f"Перевес {edge}% — "))
        if len(short) >= 15:
            return f"Перевес {edge}% — {short}"
    return _truncate(t, YT_TITLE_DISPLAY)


def build_youtube_description(
    *,
    job_id: int,
    source_data: Any = None,
    fmt: Optional[str] = None,
    hook_text: Optional[str] = None,
    cta_text: Optional[str] = None,
    scenes: Any = None,
    music_attribution: Optional[str] = None,
) -> str:
    """Description для Shorts. Ссылки кликабельны, #Shorts обязателен."""
    head = _strip_market_data(_clean(hook_text))
    body = _scene_lines(scenes)
    cta = _clean(cta_text) or "Вся аналитика — на QuantBet"

    # До кнопки «Ещё» YouTube показывает ~2 строки описания. Ссылка ниже
    # этого сгиба фактически не существует — поэтому ставим её сразу.
    # Ссылка с UTM: в описании Shorts она кликабельна, поэтому длина метки
    # роли не играет, а данные в Метрике появляются сразу.
    link = build_site_url(source="youtube", medium="shorts", fmt=fmt, job_id=job_id)
    parts = []
    if head:
        parts.append(f"{head}\n🔗 {link}")
    else:
        parts.append(f"🔗 {link}")
    if body:
        parts.append("\n".join(f"• {b}" for b in body))
    parts.append(_QUESTIONS.get((fmt or "").lower(), _QUESTION_DEFAULT))
    parts.append(cta)
    parts.append("#Shorts")
    disc = _disclaimer_for(fmt, full=True)
    if disc:
        parts.append(disc)

    music = _music_block(music_attribution)
    if music:
        parts.append(music)

    tags = build_hashtags(fmt, job_id, count=5,   # в описании — немного
                          league=_league_tag(source_data))
    parts.append(" ".join(f"#{t}" for t in tags))

    desc = "\n\n".join(p for p in parts if p)
    return desc[:YT_DESCRIPTION_MAX]


def build_youtube_tags(fmt: Optional[str], job_id: int,
                       source_data: Any = None) -> list:
    """Поле tags: БЕЗ '#'. YouTube сам матчит их с поиском."""
    return build_hashtags(fmt, job_id, count=YT_TAGS_MAX,
                          league=_league_tag(source_data))


# =====================================================================
# Единая точка входа
# =====================================================================
def build_captions(
    *,
    job_id: int,
    source_data: Any = None,
    fmt: Optional[str] = None,
    title: Optional[str] = None,
    hook_text: Optional[str] = None,
    cta_text: Optional[str] = None,
    scenes: Any = None,
    music_attribution: Optional[str] = None,
) -> CaptionBundle:
    """
    Собирает тексты для обеих платформ + прогоняет комплаенс-проверку.

    Вызывающий код (publish_job_service) обязан проверить bundle.ok
    ПЕРЕД публикацией. Нарушение -> job в 'failed' с понятной причиной,
    а не тихая заливка текста, за который прилетит ограничение.
    """
    yt_title = build_youtube_title(title, hook_text, source_data)
    yt_desc = build_youtube_description(
        job_id=job_id, fmt=fmt, source_data=source_data, hook_text=hook_text, cta_text=cta_text,
        scenes=scenes, music_attribution=music_attribution,
    )
    yt_tags = build_youtube_tags(fmt, job_id, source_data)
    ig_caption = build_instagram_caption(
        job_id=job_id, fmt=fmt, source_data=source_data, title=title, hook_text=hook_text,
        cta_text=cta_text, scenes=scenes, music_attribution=music_attribution,
    )
    return CaptionBundle(
        yt_title=yt_title,
        yt_description=yt_desc,
        yt_tags=yt_tags,
        ig_caption=ig_caption,
        # Проверяем ИСХОДНИК от LLM, а не итоговый пост: собственные
        # константы (дисклеймер/CTA) написаны осознанно и давали
        # ложные срабатывания на «не гарантирует».
        violations=check_compliance(
            _clean(title), _clean(hook_text), _clean(cta_text),
            # sanitize=False: проверяем ОРИГИНАЛ от LLM. Иначе нарушение
            # могло бы спрятаться в вырезанной рыночной части.
            *_scene_lines(scenes, max_lines=20, sanitize=False),
        ),
    )

# Страховка: наши собственные константы обязаны проходить комплаенс.
# Ужесточение правил не должно втихую ломать публикацию.
assert not check_compliance(DISCLAIMER_FULL), (
    f"DISCLAIMER_FULL не проходит комплаенс: {check_compliance(DISCLAIMER_FULL)}"
)
assert not check_compliance(DISCLAIMER_SHORT), (
    f"DISCLAIMER_SHORT не проходит комплаенс: {check_compliance(DISCLAIMER_SHORT)}"
)
