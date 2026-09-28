"""
services/video/rss_sources.py — RSS с КАТЕГОРИЯМИ (расширение режима B).

ЗАЧЕМ ПОВЕРХ rss_news.py:
  rss_news.py умеет одно: «дай свежую новость». Форматам нужно разное:
  дерзкому разбору — инфоповод и трансферные слухи, реакции — отчёт о
  матче, образованию — исторический курьёз. Без категорий все форматы
  ели одну ленту, и ролики выходили одинаковыми.
  rss_news.py НЕ ТРОГАЕМ (он в проде): этот модуль аддитивный.

ЗАВИСИМОСТИ: requests + xml.etree (stdlib), как в rss_news.py.
  feedparser НЕЛЬЗЯ: он есть только в образе scheduler, а ручное создание
  ролика исполняется в api. Ноль новых зависимостей — работает в обоих.

ИСТОЧНИКИ ПРОВЕРЕНЫ ВРУЧНУЮ (probe 28.08.2026, HTTP + средняя длина лида).
  Отброшены как нерабочие/мусорные:
    matchtv.ru/rss, football.ua/rss.xml, football365.com/feed  -> 404
    theguardian.com/football/matchreports/rss                  -> 404 (закрыт)
    soccer.ru/rss                                              -> битый XML
    espn.com/espn/rss/soccer/news                              -> 202 (антибот)
    sports.ru/rss/main.xml                                     -> avg_desc 23, нет фактуры
    skysports 12040, givemesport                               -> в «футболе» бокс, теннис, F1

ОТЧЁТЫ О МАТЧАХ — ФИЛЬТР, А НЕ ФИД. Отдельного фида match reports больше
  не существует (Guardian закрыл). Поэтому отчёты выделяем из общих лент по
  счёту в заголовке или результативному глаголу. Кандидатов меньше, чем
  новостей — это нормально: в день без подходящего отчёта формат честно
  скажет «нет данных», вместо ролика-разбора несуществующего матча.

АНТИ-ГАЛЛЮЦИНАЦИЯ: наружу отдаём только title/summary из фида. Порог длины
  лида на категорию: без фактуры LLM неизбежно начнёт домысливать счёт и
  статистику, а сервис аналитики, врущий про футбол, хуже отсутствия ролика.

АВТОРСКИЕ ПРАВА: чужой текст не переозвучиваем. Инфоповод — тема, дальше
  собственный комментарий, ссылка на источник в описании поста.

READ-ONLY (сеть на чтение). Без записи в БД.
"""
from __future__ import annotations

import html
import random
import re
from typing import Optional
from xml.etree import ElementTree as ET

import redis
import requests

from src.config import settings
from src.utils.logger import logger
from src.utils.time_utils import utc_now

# --- Категории ---
CAT_NEWS = "news"
CAT_GOSSIP = "gossip"
CAT_MATCH_REPORT = "match_report"
CAT_KNOWLEDGE = "knowledge"

CATEGORIES = (CAT_NEWS, CAT_GOSSIP, CAT_MATCH_REPORT, CAT_KNOWLEDGE)

# topic_type наружу. Для news сохраняем 'news_rss': на него уже опирается
# formats.news_take, менять контракт без нужды не будем.
_TOPIC_TYPE_BY_CAT = {
    CAT_NEWS: "news_rss",
    CAT_GOSSIP: "news_rss",
    CAT_MATCH_REPORT: "match_report_rss",
    CAT_KNOWLEDGE: "knowledge_rss",
}

# --- Фиды. weight = относительная частота выбора (богатая фактура -> выше).
# items/desc в комментариях — фактические замеры probe, для будущей ревизии.
FEEDS: list[dict] = [
    # RU: без потерь на перевод, но лиды короткие
    {"name": "Чемпионат", "lang": "ru", "weight": 3,
     "cats": (CAT_NEWS, CAT_MATCH_REPORT),
     "url": "https://www.championat.com/rss/news/football/"},          # 31 / 133
    {"name": "Sports.ru", "lang": "ru", "weight": 2,
     "cats": (CAT_NEWS, CAT_MATCH_REPORT),
     "url": "https://www.sports.ru/rss/rubric.xml?s=208"},             # 20 / 91

    # EN: фактура заметно богаче, но нужен перевод
    {"name": "The Guardian", "lang": "en", "weight": 4,
     "cats": (CAT_NEWS, CAT_MATCH_REPORT),
     "url": "https://www.theguardian.com/football/rss"},               # 61 / 723
    {"name": "BBC Sport", "lang": "en", "weight": 3,
     "cats": (CAT_NEWS, CAT_MATCH_REPORT),
     "url": "https://feeds.bbci.co.uk/sport/football/rss.xml"},        # 77 / 136
    {"name": "BBC Gossip", "lang": "en", "weight": 2,
     "cats": (CAT_GOSSIP,),
     "url": "https://feeds.bbci.co.uk/sport/football/gossip/rss.xml"}, # 24 / 159
    {"name": "90min", "lang": "en", "weight": 1,
     "cats": (CAT_NEWS,),
     "url": "https://www.90min.com/posts.rss"},                        # 90 / 138

    # ЕДИНСТВЕННЫЙ рабочий источник отчётов о матчах (проверка 28.08.2026:
    # у LaLiga/UCL/SerieA/Bundesliga-фидов Guardian счёта в заголовке НЕТ,
    # 0 из 20 у каждого). Только АПЛ, ~3-5 записей после тура. В паузы на
    # сборные категория будет пустой — это честнее, чем разбирать жеребьёвку.
    {"name": "Guardian PL", "lang": "en", "weight": 5,
     "cats": (CAT_MATCH_REPORT,),
     "url": "https://www.theguardian.com/football/premierleague/rss"},   # 20 / 3 со счётом

    # Исторические справки и статистические курьёзы — ровно то, что нужно
    # образовательному формату. Рубрика редкая (~20 записей), поэтому это
    # ДОБАВКА к нашему банку тем, а не замена ему.
    {"name": "Guardian The Knowledge", "lang": "en", "weight": 5,
     "cats": (CAT_KNOWLEDGE,),
     "url": "https://www.theguardian.com/football/series/theknowledge/rss"},  # 20 / 791
]

_TIMEOUT_SEC = 12
_UA = "Mozilla/5.0 (compatible; QuantBetBot/1.0; +https://quantbet.ru)"

_MIN_TITLE_LEN = 18
_MAX_TITLE_LEN = 220
_MAX_SUMMARY_LEN = 900

# Порог фактуры на категорию. Разный намеренно: у knowledge лиды длинные и
# содержательные (791), у новостей короче (91-140). Единый порог либо
# отсёк бы половину новостей, либо пропустил бы пустые справки.
_MIN_SUMMARY_BY_CAT = {
    CAT_NEWS: 60,
    CAT_GOSSIP: 70,
    CAT_MATCH_REPORT: 80,     # разбор требует деталей, иначе нечего разбирать
    CAT_KNOWLEDGE: 150,
}

_TAGS = re.compile(r"<[^>]+>")

# --- Форматы, из которых ролик не собрать ---
_DROP_FORMAT = re.compile(
    r"(видео|фото|опрос|онлайн|прямая трансляц|трансляци|расписание|"
    r"результаты матчей|букмекер|ставк[аи]|коэффициент|"
    # «– video» и «- видео» стоят СУФФИКСОМ, прежний «video:» их не ловил.
    r"video:|watch:|quiz:|podcast|[–—-]\s*video\s*$|[–—-]\s*видео\s*$|"
    r"free stream|weigh-?in|highlights:)",
    re.IGNORECASE,
)

# Лайв-блоги. Для новостей это мусор (репортаж в реальном времени), но для
# ОТЧЁТОВ О МАТЧАХ — единственный источник: Guardian закрыл /matchreports/rss
# и освещает матчи именно так. Завершённый лайв-блог = современный отчёт:
# "Fulham 2-3 Chelsea: Premier League – as it happened", лид 409 симв.
# Поэтому маркер вынесен из общего фильтра и применяется по категориям.
_LIVE_MARKERS = re.compile(r"(live blog|as it happened)", re.IGNORECASE)

# Хвост заголовка лайв-блога: ": Premier League – as it happened".
# В кадре и в подписи поста он бесполезен, режем.
_REPORT_TAIL = re.compile(
    r"\s*[:–—-]\s*[^:–—]*?(as it happened|live blog)\s*$", re.IGNORECASE
)

# --- Сборники и рассылки: НЕ материал, а лента из кусков ---------------
# Обнаружено на проверке 28.08.2026: в общий фид Guardian попадает
# "Emery and Watkins 'shed tears'; transfer latest; Celtic and Rangers..."
# — три сюжета в одном заголовке плюс "Email Sarah" в лиде. Это live-блог
# рубрики, а не новость. Ролик из такого собрать нельзя: 30 секунд не
# вмещают три темы, и LLM начинает выдумывать связки между ними.
# Отсекаем по СТРУКТУРЕ текста, а не по теме.
# Признаки сборника ТОЛЬКО В ЗАГОЛОВКЕ. Проверять по лиду нельзя: у
# Guardian лид общего фида сам склеен из нескольких анонсов, и такая
# проверка выкашивала нормальные материалы.
_DROP_ROUNDUP_TITLE = re.compile(
    r"(transfer\s+latest|things\s+to\s+look\s+out\s+for|"
    # «10 talking points from opening weekend» — десять сюжетов в одной
    # статье. Проверка 28.08.2026: такой материал прошёл в news_take, и
    # LLM получила Ман Юнайтед, Брентфорд и Мартинелли в одном запросе.
    r"talking\s+points|\d+\s+things\b|\d+\s+takeaways|"
    # David Squires — еженедельная КАРИКАТУРА Guardian. Текста нет,
    # разбирать нечего (проверка 28.08.2026: попала в news_take).
    r"squires\s+on\b|cartoon|in\s+pictures|photo\s+essay|"
    # Анонсы составов — не инфоповод: событие ещё не произошло, разбирать
    # нечего («Акрон» — ЦСКА: стартовые составы», проверка 28.08.2026).
    r"стартовы[ей]\s+состав|составы\s+команд|"
    r"probable\s+line-?ups?|confirmed\s+line-?ups?|team\s+news:|"
    # «Sign up to the Sport in Focus newsletter» — рассылка, а не новость.
    # В лиде мы её вырезали, но в ЗАГОЛОВКЕ не проверяли (28.08.2026).
    r"sign\s+up\s+to|newsletter|subscribe\s+to|"
    r"what\s+we\s+learned|best\s+of\s+the\s+week|weekend\s+review|"
    r"football\s+daily|clockwatch|rumour\s+mill|"
    r"—\s*live\b|–\s*live\b|\slive\s*$|"
    r"preview\s+no\.?\s*\d+|"
    r"обзор\s+тура|дайджест|итоги\s+дня|все\s+новости\s+дня)",
    re.IGNORECASE,
)

# Служебная обвязка рассылок. НЕ причина отказа, а мусор для вырезания.
# Проверка 28.08.2026: по фразе "Mail us with your questions" мы отсекли
# 19 записей The Knowledge из 20 — это подпись рубрики, стоящая в КАЖДОМ
# лиде. Материал при этом отличный. Урок: служебный текст вырезаем,
# материал не выбрасываем.
_BOILERPLATE = re.compile(
    r"(mail\s+us\b[^“\"]{0,120}|email\s+[a-z]+\b|"
    r"sign\s+up[^.]{0,80}\.?|subscribe[^.]{0,80}\.?|newsletter[^.]{0,80}\.?)",
    re.IGNORECASE,
)

# The Knowledge открывает лид перечнем ДРУГИХ вопросов выпуска:
# "Plus: youngest players to score…, an apology to Albert Kidd…".
# Для 30-секундного ролика это шум: LLM смешает три сюжета в один.
_KNOWLEDGE_PLUS = re.compile(
    r"^plus:\s*.*?(?=mail\s+us|[“\"]|$)", re.IGNORECASE | re.DOTALL
)

# Хвост дайджестов BBC: "- Monday's gossip". В заголовке ролика бесполезен.
_GOSSIP_TAIL = re.compile(r"\s*[-–—]\s*\w+'?s?\s*gossip\s*$", re.IGNORECASE)

# Заголовок из нескольких сюжетов через ';' — тот же признак сборника.
_MULTI_TOPIC_TITLE = re.compile(r";.*;")

# " | " в заголовке Guardian = НАЗВАНИЕ СЕРИИ или подпись автора колонки:
#   "...most clubs in their career? | The Knowledge"
#   "Is NBC's coverage too English? | Leander Schaerlaeckens"
# У обычной новости этого разделителя нет. Для news/gossip такие материалы
# — не инфоповод: knowledge живёт в своей категории, а медиакритика и
# авторские эссе не превращаются в 30-секундный разбор.
# Для CAT_KNOWLEDGE проверка НЕ применяется: там " | The Knowledge" стоит
# в каждом заголовке по определению.
_COLUMN_MARK = re.compile(r"\s\|\s")


def _is_roundup(title: str) -> bool:
    """True, если ЗАГОЛОВОК выдаёт сборник/рассылку/лайв."""
    if _MULTI_TOPIC_TITLE.search(title):
        return True
    return bool(_DROP_ROUNDUP_TITLE.search(title))


# Хвосты, которыми источники обрывают лид в RSS. Фактуры не несут,
# но съедают лимит символов и попадают в промпт как «текст новости».
_LEAD_TAIL = re.compile(
    r"(continue\s+reading\.{0,3}|read\s+more\.{0,3}|"
    r"подробнее\s+на\s+сайте|читать\s+далее)\s*$",
    re.IGNORECASE,
)


def strip_boilerplate(summary: str, category: str) -> str:
    """
    Убирает из лида служебный текст источника, оставляя фактуру.
    Урезание применяем только если после него осталось чем наполнить
    ролик: пустой лид хуже зашумлённого — LLM начнёт домысливать.
    """
    s = summary or ""
    if category == CAT_KNOWLEDGE:
        candidate = _KNOWLEDGE_PLUS.sub("", s, count=1).strip()
        if len(candidate) >= 80:
            s = candidate
    s = _BOILERPLATE.sub(" ", s)
    s = _LEAD_TAIL.sub("", s.strip())
    return re.sub(r"\s+", " ", s).strip()


def clean_title(title: str, category: str) -> str:
    """Заголовок без служебных хвостов источника."""
    if category == CAT_GOSSIP:
        return _GOSSIP_TAIL.sub("", title).strip()
    if category == CAT_MATCH_REPORT:
        return _REPORT_TAIL.sub("", title).strip()
    return title


# --- Не футбол. EN-фиды подмешивают бокс, теннис, F1, NFL ---
_NOT_FOOTBALL = re.compile(
    r"\b(tennis|boxing|\bufc\b|\bmma\b|formula\s*1|\bf1\b|grand prix|"
    r"cricket|rugby|golf|\bnba\b|\bnfl\b|\bnhl\b|baseball|olympic|us open|"
    r"теннис|бокс|хоккей|баскетбол|биатлон|формула-?1|шахмат)\b",
    re.IGNORECASE,
)

# --- Стоп-лист бренда: политика, криминал, трагедии, беспорядки. ---
# Не цензура, а защита охватов: на автопилоте ролик уходит БЕЗ ревью, а
# такие темы в ленте аналитического сервиса собирают токсичные
# комментарии и режутся алгоритмами площадок.
_DROP_TOPIC_RU = re.compile(
    r"\b("
    r"политик\w*|санкц\w*|войн[аыуе]|военн\w*|бойкот\w*|"
    r"отстранени\w*\s+росси\w*|недопуск\w*|"
    r"допинг\w*|расизм\w*|расистск\w*|"
    # ВНИМАНИЕ: 'дисквалификация' УБРАНА намеренно. Бан тренера на
    # 2 матча — рядовая футбольная новость и отличный повод для
    # саркастичного разбора. Криминал ловят соседние паттерны.
    r"суда?|судебн\w*|иск[ау]?|уголовн\w*|арест\w*|задержан\w*|"
    r"тюрьм\w*|налог\w*|мошенничеств\w*|коррупц\w*|стероид\w*|"
    r"смерт\w*|погиб\w*|умер\w*|скончал\w*|траур\w*|"
    r"госпитализ\w*|тяжёл\w*\s+травм\w*|"
    r"митинг\w*|протест\w*|беспорядк\w*|драк[аиу]"
    r")\b",
    re.IGNORECASE,
)
_DROP_TOPIC_EN = re.compile(
    r"\b("
    r"politic\w*|sanction\w*|\bwar\b|boycott\w*|"
    r"doping|banned\s+substance|racis\w*|racial\s+abuse|"
    r"court|lawsuit|charged\s+with|arrest\w*|jail\w*|prison|fraud|corruption|"
    r"tax\s+evasion|betting\s+charge\w*|match-?fixing|"
    r"died|death|dies|passed\s+away|tribute\w*|funeral|"
    r"hospitalis\w*|hospitaliz\w*|life-?threatening|"
    r"riot\w*|disorder|violence|protest\w*|assault"
    r")\b",
    re.IGNORECASE,
)

# --- Признаки отчёта о матче (фида match reports больше нет) ---
_SCORE_RE = re.compile(r"\b\d{1,2}\s*[:\-–]\s*\d{1,2}\b")
_REPORT_RU = re.compile(
    r"\b(обыгра\w+|разгроми\w+|переигра\w+|уступил\w*|проигра\w+|"
    r"победил\w*|сыгра\w+\s+вничью|ничь[яю]\w*|вырва\w+\s+побед\w*|"
    r"дубл[ья]|хет-?трик|автогол\w*|разгром\w*)\b",
    re.IGNORECASE,
)
_REPORT_EN = re.compile(
    r"\b(beat|beaten|thrash\w*|hammer\w*|hel[dp]\s+to|drew|draw\s+with|"
    r"defeat\w*|edge[ds]?\s+past|win\s+over|victory\s+over|comeback|"
    r"hat-?trick|brace|stunn\w*|snatch\w*|seal\w*\s+win)\b",
    re.IGNORECASE,
)

# --- Анти-повтор, паттерн 1:1 как в topic_bank.py / rss_news.py ---
_RECENT_KEY_TPL = "qb:video:rss_sources:recent:{cat}"
_RECENT_KEEP = 60

redis_client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)


# =====================================================================
# helpers
# =====================================================================
def _clean(raw: Optional[str]) -> str:
    """HTML/CDATA/сущности -> чистый текст в одну строку."""
    if not raw:
        return ""
    t = _TAGS.sub(" ", str(raw))
    t = html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def _recent(cat: str) -> set:
    try:
        key = _RECENT_KEY_TPL.format(cat=cat)
        return set(redis_client.lrange(key, 0, _RECENT_KEEP - 1) or [])
    except Exception as e:  # noqa: BLE001 — Redis не должен ронять источник
        logger.error(f"❌ rss_sources: чтение recent[{cat}]: {e}")
        return set()


def _push_recent(cat: str, ref: str) -> None:
    try:
        key = _RECENT_KEY_TPL.format(cat=cat)
        redis_client.lpush(key, ref)
        redis_client.ltrim(key, 0, _RECENT_KEEP - 1)
    except Exception as e:  # noqa: BLE001
        logger.error(f"❌ rss_sources: запись recent[{cat}]: {e}")


def is_safe_topic(title: str, summary: str) -> bool:
    """True, если инфоповод пригоден для бренда (спорт, а не политика/криминал)."""
    blob = f"{title} {summary}"
    return not (_DROP_TOPIC_RU.search(blob) or _DROP_TOPIC_EN.search(blob))


def is_football(title: str, summary: str) -> bool:
    """False, если материал про другой вид спорта (EN-фиды их подмешивают)."""
    return not _NOT_FOOTBALL.search(f"{title} {summary}")


def looks_like_match_report(title: str, summary: str) -> bool:
    """
    Похоже ли на отчёт о состоявшемся матче.
    Счёт в заголовке — сильнейший признак; иначе требуем результативный
    глагол. Отдельного фида отчётов больше нет, поэтому только так.
    """
    # СЧЁТ В ЗАГОЛОВКЕ — единственный надёжный признак отчёта о матче.
    #
    # Более мягкие правила проверены и отвергнуты (28.08.2026):
    #   «глагол ИЛИ счёт где угодно» -> прошли жеребьёвка ЛЧ и трансфер;
    #   «глагол в заголовке И счёт где угодно» -> прошёл очерк «Lincoln
    #   spirits soar despite defeat» — лирика про собор и атмосферу, где
    #   матч лишь фон. Слово defeat стояло в заголовке, счёт 3-1 в лиде.
    #
    # Цена решения: категория даёт 3-4 записи в неделю (Guardian PL) и
    # пустеет в паузы на сборные. Это осознанно: на автопилоте ролик
    # уходит в публикацию без человека, и «разбор матча» про архитектуру
    # собора обойдётся дороже пропущенного слота.
    return bool(_SCORE_RE.search(title))


def list_feeds(category: Optional[str] = None) -> list[dict]:
    """Фиды (все или по категории). Копии — вызывающий не мутирует справочник."""
    if category is None:
        return [dict(f) for f in FEEDS]
    return [dict(f) for f in FEEDS if category in f["cats"]]


# =====================================================================
# fetch
# =====================================================================
def _fetch_feed(feed: dict, category: str) -> list[dict]:
    """Один фид -> пригодные записи категории. Сбой = [], не исключение."""
    try:
        r = requests.get(feed["url"], timeout=_TIMEOUT_SEC,
                         headers={"User-Agent": _UA})
        r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception as e:  # noqa: BLE001 — недоступность фида штатна
        logger.warning(f"⚠️ rss_sources: фид '{feed['name']}' недоступен: {e}")
        return []

    min_summary = _MIN_SUMMARY_BY_CAT[category]
    out: list[dict] = []

    for item in root.iter("item"):
        title = clean_title(_clean(item.findtext("title")), category)
        # Обвязку рассылки вырезаем ДО проверки длины: иначе порог
        # отсеет материал за счёт служебного текста, а не фактуры.
        summary = strip_boilerplate(_clean(item.findtext("description")), category)
        link = (item.findtext("link") or "").strip()

        if not (_MIN_TITLE_LEN <= len(title) <= _MAX_TITLE_LEN):
            continue
        if len(summary) < min_summary:
            continue                      # мало фактуры -> риск галлюцинации
        if _DROP_FORMAT.search(title) or _DROP_FORMAT.search(summary):
            continue
        if category != CAT_MATCH_REPORT and _LIVE_MARKERS.search(f"{title} {summary}"):
            continue
        if _is_roundup(title):
            continue
        if category in (CAT_NEWS, CAT_GOSSIP) and _COLUMN_MARK.search(title):
            continue
        if not is_football(title, summary):
            continue
        if not is_safe_topic(title, summary):
            logger.info("rss_sources: стоп-лист отсёк: %s", title[:70])
            continue
        if category == CAT_MATCH_REPORT and not looks_like_match_report(title, summary):
            continue

        out.append({
            "title": title,
            "summary": summary[:_MAX_SUMMARY_LEN],
            # Дайджест = в записи несколько сюжетов (BBC gossip: 3 слуха).
            # Заголовок называет ГЛАВНЫЙ — промпт обязан взять только его,
            # иначе в 30 секунд полезут три темы и ролик рассыплется.
            "is_digest": category == CAT_GOSSIP,
            "link": link,
            "source": feed["name"],
            "lang": feed["lang"],
            "category": category,
            "published": _clean(item.findtext("pubDate")),
            "_weight": int(feed.get("weight", 1)),
        })
    return out


def _weighted_pick(pool: list[dict], limit: int, rng: random.Random) -> list[dict]:
    """
    Выбор с учётом веса фида, без повторов записей.
    Богатый лид (Guardian 723 симв.) даёт лучший скрипт, чем короткий
    (Sports.ru 91) — поэтому шансы не равны.
    """
    picked: list[dict] = []
    remaining = list(pool)
    for _ in range(min(limit, len(remaining))):
        bag: list[dict] = []
        for it in remaining:
            bag.extend([it] * max(1, it.get("_weight", 1)))
        chosen = rng.choice(bag)
        picked.append(chosen)
        remaining = [x for x in remaining if x is not chosen]
    return picked


def fetch_topic(
    category: str,
    limit: int = 1,
    seed: Optional[int] = None,
) -> dict:
    """
    Тема из RSS указанной категории.

    Контракт возврата ИДЕНТИЧЕН режимам A и C (topics.py / topic_bank.py) —
    script_gen не должен различать источники по структуре.

    needs_translation=True означает: источник англоязычный, ролик всё равно
    обязан быть на русском. Это флаг для промпт-билдера, а не рекомендация.
    """
    if category not in CATEGORIES:
        raise KeyError(
            f"Неизвестная RSS-категория '{category}'. Доступны: {list(CATEGORIES)}"
        )

    rng = random.Random(seed)

    pool: list[dict] = []
    for feed in list_feeds(category):
        pool.extend(_fetch_feed(feed, category))

    # Дедуп по ссылке (одну новость перепечатывают несколько источников).
    seen_links: set = set()
    unique: list[dict] = []
    for it in pool:
        key = it["link"] or it["title"].lower()
        if key in seen_links:
            continue
        seen_links.add(key)
        unique.append(it)

    if not unique:
        logger.info("rss_sources: категория '%s' пуста (фиды/фильтры).", category)
        return {
            "topic_type": _TOPIC_TYPE_BY_CAT[category],
            "mode": "B",
            "rss_category": category,
            "generated_at": utc_now().isoformat(),
            "count": 0,
            "items": [],
            "_note": "no_items_after_filters",
        }

    recent = _recent(category)
    fresh = [n for n in unique if (n["link"] or n["title"]) not in recent]
    candidates = fresh or unique   # всё видели недавно -> снимаем ограничение

    limit = max(1, min(int(limit), len(candidates)))
    picked = _weighted_pick(candidates, limit, rng)
    for n in picked:
        _push_recent(category, n["link"] or n["title"])

    # _weight — служебное, наружу не отдаём.
    items = [{k: v for k, v in n.items() if not k.startswith("_")} for n in picked]

    logger.info(
        "rss_sources[%s]: пул=%d уникальных=%d свежих=%d выбрано=%d",
        category, len(pool), len(unique), len(fresh), len(items),
    )
    return {
        "topic_type": _TOPIC_TYPE_BY_CAT[category],
        "mode": "B",
        "rss_category": category,
        "generated_at": utc_now().isoformat(),
        "count": len(items),
        # title верхнего уровня нужен рендереру хуков (плейсхолдер {topic})
        "title": items[0]["title"],
        "lang": items[0]["lang"],
        "needs_translation": items[0]["lang"] != "ru",
        "items": items,
    }


# =====================================================================
# Диагностика (для админки и ручной проверки)
# =====================================================================
def explain_drop(title: str, summary: str, category: str = CAT_NEWS) -> Optional[str]:
    """
    Почему запись отсеяна. None = прошла бы.

    Нужна, чтобы настраивать фильтры ПО ФАКТАМ, а не по догадкам: при
    первой проверке отсеялись «Women's Super League preview» и новости
    про новую форму клубов, и без этой функции пришлось бы гадать, какой
    именно паттерн сработал и в заголовке он или в лиде.
    """
    min_summary = _MIN_SUMMARY_BY_CAT.get(category, 60)
    title = clean_title(title, category)
    summary = strip_boilerplate(summary, category)
    if not (_MIN_TITLE_LEN <= len(title) <= _MAX_TITLE_LEN):
        return f"длина заголовка {len(title)} вне [{_MIN_TITLE_LEN},{_MAX_TITLE_LEN}]"
    if len(summary) < min_summary:
        return f"лид {len(summary)} симв. < порога {min_summary} для '{category}'"

    if _MULTI_TOPIC_TITLE.search(title):
        return "сборник -> несколько сюжетов через ';' в заголовке"
    m = _DROP_ROUNDUP_TITLE.search(title)
    if m:
        return f"сборник -> «{m.group(0)}» (заголовок)"
    if category in (CAT_NEWS, CAT_GOSSIP) and _COLUMN_MARK.search(title):
        return "колонка/серия -> разделитель ' | ' в заголовке"

    if category != CAT_MATCH_REPORT:
        m = _LIVE_MARKERS.search(f"{title} {summary}")
        if m:
            return f"лайв-блог -> «{m.group(0)}» (разрешён только для отчётов)"

    checks = (
        ("формат",        _DROP_FORMAT),
        ("не футбол",     _NOT_FOOTBALL),
        ("стоп-лист RU",  _DROP_TOPIC_RU),
        ("стоп-лист EN",  _DROP_TOPIC_EN),
    )
    for where, text in (("заголовок", title), ("лид", summary)):
        for name, rx in checks:
            m = rx.search(text)
            if m:
                return f"{name} -> «{m.group(0)}» ({where})"
    if category == CAT_MATCH_REPORT and not looks_like_match_report(title, summary):
        return "не похоже на отчёт о матче (нет счёта или результативного глагола)"
    return None


def feed_health() -> list[dict]:
    """
    Живость и урожайность каждого фида по его категориям.
    Ходит в сеть. Нужна, чтобы заметить умерший фид ДО того, как
    автопилот начнёт пропускать слоты.
    """
    report: list[dict] = []
    for feed in FEEDS:
        row = {"name": feed["name"], "lang": feed["lang"], "url": feed["url"]}
        for cat in feed["cats"]:
            row[cat] = len(_fetch_feed(feed, cat))
        report.append(row)
    return report
