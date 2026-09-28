"""
services/video/rss_news.py — РЕЖИМ B: инфоповоды из спортивных RSS.

ЗАЧЕМ ОТДЕЛЬНО ОТ rss.py:
  rss.py построен на feedparser, который есть ТОЛЬКО в образе scheduler
  (это указано в его же docstring). Ручное создание ролика исполняется в
  контейнере api, где feedparser отсутствует -> импорт упал бы. RSS —
  обычный XML, поэтому здесь stdlib xml.etree + requests: ноль новых
  зависимостей, работает в обоих контейнерах.

АНТИ-ГАЛЛЮЦИНАЦИЯ (главное правило этого источника):
  Наружу отдаём ТОЛЬКО заголовок и лид из фида. LLM получает их как
  единственный источник фактов и пишет АНАЛИТИЧЕСКИЙ УГОЛ, а не
  пересказывает статистику по памяти. Модель, вспоминающая счёт или
  число голов, ошибётся — и сервис прогнозов начнёт врать про футбол.
  Поэтому берём новости только с непустым лидом: без фактуры LLM
  неизбежно начнёт домысливать.

АВТОРСКИЕ ПРАВА: чужой текст не переозвучиваем и не переписываем целиком.
  Используем инфоповод как тему и даём собственный комментарий со
  ссылкой на источник в описании поста.

READ-ONLY (сеть на чтение), без записи в БД.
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

# Источники проверены вручную: HTTP 200 + непустой <description>.
# sport-express (404) и rsport.ria (301) отброшены как нерабочие.
FEEDS: list[dict] = [
    {"name": "Чемпионат", "url": "https://www.championat.com/rss/news/football/"},
    {"name": "Sports.ru", "url": "https://www.sports.ru/rss/rubric.xml?s=208"},
]

_TIMEOUT_SEC = 12
_UA = "Mozilla/5.0 (compatible; QuantBetBot/1.0; +https://quantbet.ru)"

_MIN_TITLE_LEN = 20
_MAX_TITLE_LEN = 200
# Порог фактуры: короче — LLM нечего интерпретировать, начнёт выдумывать.
_MIN_SUMMARY_LEN = 60
_MAX_SUMMARY_LEN = 700

# Форматы, которые не превращаются в осмысленный ролик-разбор.
_DROP_FORMAT = re.compile(
    r"(видео|фото|опрос|онлайн|прямая трансляция|трансляци|расписание|"
    r"результаты матчей|букмекер|ставк[аи]|коэффициент)",
    re.IGNORECASE,
)

# ТЕМАТИЧЕСКИЙ СТОП-ЛИСТ. Не цензура, а защита бренда и охватов:
# политика, война, санкции, допинг, уголовщина и трагедии в ленте
# аналитического сервиса собирают токсичные комментарии и режут показы
# алгоритмами площадок. На автопилоте ролик уходит БЕЗ ревью, поэтому
# отсекаем такие инфоповоды на входе, а не на выходе.
_DROP_TOPIC = re.compile(
    r"\b("
    # политика и её производные
    r"политик\w*|санкц\w*|войн[аыуе]|военн\w*|бойкот\w*|"
    r"отстранени\w*\s+росси\w*|недопуск\w*|"
    # дисциплинарка и криминал (\b важен: 'суд' иначе ловит 'судейство',
    # а разбор судейства — нормальная футбольная тема)
    r"допинг\w*|дисквалификац\w*|расизм\w*|расистск\w*|"
    r"суда?|судебн\w*|иск[ау]?|уголовн\w*|арест\w*|задержан\w*|"
    r"тюрьм\w*|налог\w*|мошенничеств\w*|коррупц\w*|"
    # трагедии
    r"смерт\w*|погиб\w*|умер\w*|скончал\w*|траур\w*|"
    r"госпитализ\w*|тяжёл\w*\s+травм\w*|"
    # беспорядки
    r"митинг\w*|протест\w*|беспорядк\w*|драк[аиу]"
    r")\b",
    re.IGNORECASE,
)


def _is_safe_topic(title: str, summary: str) -> bool:
    """True, если инфоповод пригоден для бренда (спорт, а не политика/криминал)."""
    blob = f"{title} {summary}"
    return not _DROP_TOPIC.search(blob)
_TAGS = re.compile(r"<[^>]+>")

# Анти-повтор новостей (Redis-паттерн 1:1 как в topic_bank.py).
_RECENT_KEY = "qb:video:rss_news:recent"
_RECENT_KEEP = 40

redis_client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)


def _clean(raw: Optional[str]) -> str:
    """HTML/CDATA/сущности -> чистый текст в одну строку."""
    if not raw:
        return ""
    t = _TAGS.sub(" ", str(raw))
    t = html.unescape(t)
    return re.sub(r"\s+", " ", t).strip()


def _recent_ids() -> set:
    try:
        return set(redis_client.lrange(_RECENT_KEY, 0, _RECENT_KEEP - 1) or [])
    except Exception as e:  # noqa: BLE001 — Redis не должен ронять источник
        logger.error(f"❌ rss_news: чтение recent из Redis: {e}")
        return set()


def _push_recent(key: str) -> None:
    try:
        redis_client.lpush(_RECENT_KEY, key)
        redis_client.ltrim(_RECENT_KEY, 0, _RECENT_KEEP - 1)
    except Exception as e:  # noqa: BLE001
        logger.error(f"❌ rss_news: запись recent в Redis: {e}")


def _fetch_feed(feed: dict) -> list[dict]:
    """Один фид -> список пригодных новостей. Сбой = пустой список, не исключение."""
    try:
        r = requests.get(feed["url"], timeout=_TIMEOUT_SEC, headers={"User-Agent": _UA})
        r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception as e:  # noqa: BLE001 — недоступность фида штатна
        logger.warning(f"⚠️ rss_news: фид '{feed['name']}' недоступен: {e}")
        return []

    out: list[dict] = []
    for item in root.iter("item"):
        title = _clean(item.findtext("title"))
        summary = _clean(item.findtext("description"))
        link = (item.findtext("link") or "").strip()

        if not (_MIN_TITLE_LEN <= len(title) <= _MAX_TITLE_LEN):
            continue
        if len(summary) < _MIN_SUMMARY_LEN:
            continue  # мало фактуры -> риск галлюцинации
        if _DROP_FORMAT.search(title) or _DROP_FORMAT.search(summary):
            continue
        if not _is_safe_topic(title, summary):
            logger.info("rss_news: тема отсеяна стоп-листом: %s", title[:70])
            continue

        out.append({
            "title": title,
            "summary": summary[:_MAX_SUMMARY_LEN],
            "link": link,
            "source": feed["name"],
            "published": _clean(item.findtext("pubDate")),
        })
    return out


def fetch_news_topic(limit: int = 1, seed: Optional[int] = None) -> dict:
    """
    Инфоповод для ролика-разбора.

    Контракт возврата ИДЕНТИЧЕН режимам A и C — script_gen не должен
    различать источники по структуре.

    Выбор случайный среди свежих (не из последних _RECENT_KEEP), а не
    «самая верхняя новость»: топ фида одинаков для всех, кто его читает,
    и лента получилась бы предсказуемой.
    """
    rng = random.Random(seed)

    pool: list[dict] = []
    for feed in FEEDS:
        pool.extend(_fetch_feed(feed))

    if not pool:
        return {"topic_type": "news_rss", "mode": "B",
                "generated_at": utc_now().isoformat(),
                "count": 0, "items": [], "_note": "feeds_unavailable"}

    recent = _recent_ids()
    fresh = [n for n in pool if (n["link"] or n["title"]) not in recent]
    candidates = fresh or pool  # всё видели недавно -> снимаем ограничение

    limit = max(1, min(int(limit), len(candidates)))
    picked = rng.sample(candidates, limit)
    for n in picked:
        _push_recent(n["link"] or n["title"])

    logger.info("rss_news: пул=%d свежих=%d выбрано=%d", len(pool), len(fresh), len(picked))
    return {
        "topic_type": "news_rss",
        "mode": "B",
        "generated_at": utc_now().isoformat(),
        "count": len(picked),
        # title верхнего уровня нужен рендереру хуков ({topic} в банке хуков)
        "title": picked[0]["title"],
        "items": picked,
    }
