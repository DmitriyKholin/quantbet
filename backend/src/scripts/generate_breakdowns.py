import argparse
import hashlib
import html
import json
import os
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

from sqlalchemy import text

from src.config import settings
from src.db.database import SessionLocal
from src.utils.logger import logger


TELEGRAM_URL = "https://t.me/bald_charlatan"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = os.getenv("OPENROUTER_BREAKDOWNS_MODEL", os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini"))

DAILY_MIN_ARTICLES = int(os.getenv("BREAKDOWNS_DAILY_MIN", "2"))
DAILY_MAX_ARTICLES = int(os.getenv("BREAKDOWNS_DAILY_MAX", "20"))
RSS_TIMEOUT_SECONDS = int(os.getenv("BREAKDOWNS_RSS_TIMEOUT", "20"))
DAILY_TRANSFER_MIN = int(os.getenv("BREAKDOWNS_DAILY_TRANSFER_MIN", "2"))
DAILY_TELEGRAM_MAX = int(os.getenv("BREAKDOWNS_DAILY_TELEGRAM_MAX", "5"))
TELEGRAM_PER_RUN_MAX = int(os.getenv("BREAKDOWNS_TELEGRAM_PER_RUN_MAX", "2"))
# post_match в TG только если явно включено (по умолчанию нет — меньше дублей)
TELEGRAM_NOTIFY_POST = os.getenv("BREAKDOWNS_TELEGRAM_NOTIFY_POST", "0") == "1"

RSS_FEEDS = [
    "https://www.championat.com/rss/news/football/",
    "https://www.sports.ru/rss/rubric.xml?s=208",
    "https://football24.ru/rss.xml",
    "https://www.sport-express.ru/services/materials/news/football/se/",
]

MATCH_KEYWORDS = (
    "матч", "игра", "тур", "финал", "дерби", "против", "сыграет", "сыграют",
    "встретится", "встретятся", "перед матчем", "анонс", "превью", "состав",
    "чемпионат", "кубок", "лига", "рпл", "апл", "серия а", "ла лига", "бундеслига",
    "лига чемпионов", "лига европы",
)
PRE_KEYWORDS = (
    "сыграет", "сыграют", "встретится", "встретятся", "перед матчем", "анонс",
    "превью", "состав", "заявка", "готовится", "ожидается", "сегодня", "завтра",
)
POST_KEYWORDS = (
    "обыграл", "обыграла", "обыграли", "победил", "победила", "победили",
    "проиграл", "проиграла", "проиграли", "сыграл", "сыграла", "сыграли",
    "разгромил", "разгромила", "уступил", "уступила", "ничья", "итоги",
    "после матча", "завершился", "закончился", "счёт", "счет", "гол", "голы",
    "поражение", "поражения", "выбил", "выбила", "выбили", "вылетел", "вылетела",
    "вышел", "вышла", "вышли", "прошел", "прошла", "прошли",
)
TRANSFER_KEYWORDS = (
    "трансфер", "трансферы", "трансферный", "трансферные", "трансферное окно",
    "переход", "аренда", "контракт", "новый контракт", "подписал", "подписала",
    "подписать", "подписание", "перешёл", "перешел", "перешла", "уйдёт", "уйдет",
    "не перейдёт", "не перейдет", "останется", "близок", "близка", "близки",
    "интересуется", "следит", "купить", "продать", "выкупить", "новичок",
    "сделка", "зарплата", "агент", "клуб хочет", "клуб готов", "переговор",
    "переговоры", "инсайд", "инсайды", "слух", "слухи", "предложила",
    "предложил", "предложение", "планы на лето", "трансферные планы",
)

TEAM_SEPARATORS = (" — ", " - ", " – ", " vs ", " VS ", " против ")


@dataclass(frozen=True)
class RssItem:
    source_name: str
    source_url: str
    title: str
    summary: str
    link: str
    published_at: str | None


def slugify(value: str) -> str:
    value = value.lower().strip()
    value = value.replace("ё", "е")
    value = re.sub(r"[^a-z0-9а-я\s-]", "", value, flags=re.IGNORECASE)
    value = re.sub(r"[\s_]+", "-", value)
    value = re.sub(r"-+", "-", value)
    return value.strip("-")[:120] or "quantbet-breakdown"


def text_hash(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()[:12]


def strip_tags(value: str) -> str:
    value = html.unescape(value or "")
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def normalize_text(value: str) -> str:
    value = (value or "").lower().replace("ё", "е")
    value = re.sub(r"[^a-zа-я0-9\s-]", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def parse_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return None


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def child_text(element: ET.Element, names: tuple[str, ...]) -> str:
    for child in list(element):
        if local_name(child.tag) in names:
            return "".join(child.itertext()).strip()
    return ""


def child_link(element: ET.Element) -> str:
    for child in list(element):
        name = local_name(child.tag)
        if name == "link":
            href = child.attrib.get("href")
            if href:
                return href.strip()
            text_value = "".join(child.itertext()).strip()
            if text_value:
                return text_value
    return ""


def fetch_url(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "QuantBetBot/1.0 (+https://quantbet.ru/breakdowns)",
            "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        },
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=RSS_TIMEOUT_SECONDS) as response:
        return response.read()


def parse_feed(source_url: str) -> list[RssItem]:
    try:
        raw = fetch_url(source_url)
        root = ET.fromstring(raw)
    except Exception as exc:
        logger.warning(f"RSS feed failed: {source_url} | {exc}")
        return []

    source_name = child_text(root, ("title",)) or source_url
    channel = root.find("channel")
    if channel is not None:
        source_name = child_text(channel, ("title",)) or source_name
        entries = channel.findall("item")
    else:
        entries = [item for item in root.iter() if local_name(item.tag) == "entry"]

    items: list[RssItem] = []
    for entry in entries[:30]:
        title = strip_tags(child_text(entry, ("title",)))
        summary = strip_tags(child_text(entry, ("description", "summary", "content", "encoded")))
        link = child_link(entry)
        published_raw = child_text(entry, ("pubdate", "published", "updated"))
        published_at = parse_date(published_raw)

        if not title or not link:
            continue

        items.append(
            RssItem(
                source_name=strip_tags(source_name)[:120],
                source_url=source_url,
                title=title[:500],
                summary=summary[:900],
                link=link[:1000],
                published_at=published_at,
            )
        )

    return items


def load_rss_items() -> list[RssItem]:
    seen: set[str] = set()
    items: list[RssItem] = []

    for feed_url in RSS_FEEDS:
        for item in parse_feed(feed_url):
            key = normalize_text(item.link or item.title)
            if key in seen:
                continue
            seen.add(key)
            items.append(item)
        time.sleep(0.4)

    items.sort(key=lambda item: item.published_at or "", reverse=True)
    return items


def item_blob(item: RssItem) -> str:
    return normalize_text(f"{item.title} {item.summary}")


def is_transfer_item(item: RssItem) -> bool:
    blob = item_blob(item)
    return any(keyword in blob for keyword in TRANSFER_KEYWORDS)


def is_match_item(item: RssItem) -> bool:
    blob = item_blob(item)
    if is_transfer_item(item):
        return False
    return any(keyword in blob for keyword in MATCH_KEYWORDS) or extract_event_key(item.title) is not None


def is_pre_item(item: RssItem) -> bool:
    blob = item_blob(item)
    return is_match_item(item) and not any(keyword in blob for keyword in POST_KEYWORDS)


def is_post_item(item: RssItem) -> bool:
    blob = item_blob(item)
    return is_match_item(item) and any(keyword in blob for keyword in POST_KEYWORDS)


def extract_event_key(title: str) -> str | None:
    clean = re.sub(r"\s+", " ", title or "").strip()
    for separator in TEAM_SEPARATORS:
        if separator not in clean:
            continue
        left, right = clean.split(separator, 1)
        left = re.sub(r"^[^а-яa-z0-9]+|[^а-яa-z0-9]+$", "", left, flags=re.IGNORECASE).strip()
        right = re.split(r"[:.?!,]| в | на | после | перед | прогноз | анонс", right, maxsplit=1, flags=re.IGNORECASE)[0]
        right = re.sub(r"^[^а-яa-z0-9]+|[^а-яa-z0-9]+$", "", right, flags=re.IGNORECASE).strip()

        if 2 <= len(left) <= 60 and 2 <= len(right) <= 60:
            return slugify(f"{left}-{right}")
    return None


def fallback_event_key(item: RssItem) -> str:
    event_key = extract_event_key(item.title)
    if event_key:
        return event_key

    blob = normalize_text(item.title)
    words = [word for word in blob.split() if len(word) >= 4][:8]
    if words:
        return slugify("-".join(words))

    return f"rss-{text_hash(item.link or item.title)}"


IMPORTANT_COMPETITIONS = (
    "чм-2026", "чм 2026", "чемпионат мира", "world cup", "fifa world cup",
    "лига чемпионов", "champions league",
    "лига европы", "europa league",
    "евро", "euro",
    "рпл", "премьер-лига", "апл", "ла лига", "серия а", "бундеслига",
    "кубок", "финал", "полуфинал", "четвертьфинал", "1/8", "1/16", "плей-офф",
)

IMPORTANT_TEAMS = (
    "аргентина", "бразилия", "англия", "испания", "франция", "германия",
    "португалия", "италия", "нидерланды", "хорватия", "бельгия",
    "манчестер сити", "манчестер юнайтед", "ливерпуль", "арсенал", "челси",
    "реал", "барселона", "атлетико", "бавария", "боруссия", "псж",
    "интер", "милан", "ювентус", "наполи",
    "зенит", "спартак", "цска", "динамо", "локомотив", "краснодар",
)

DIRECT_MATCH_WORDS = (
    "обыграл", "обыграла", "обыграли", "победил", "победила", "победили",
    "разгромил", "разгромила", "уступил", "уступила", "сыграет", "сыграют",
    "встретится", "встретятся", "матч", "игра", "финал", "полуфинал",
    "четвертьфинал", "плей-офф", "дерби", "превью", "анонс",
)

QUOTE_NOISE_RE = re.compile(
    r"(ответил[а]? на вопрос|выступил[а]? с .*заявлен|заявил[а]?|сказал[а]?|"
    r"рассказал[а]?|назвал[а]?|оценил[а]?|прокомментировал[а]?|поделил[асься]+ мнением|"
    r"мостовой|губерниев|орлов|уткин|агент|инсайдер|предчувствие|интуиц)",
    flags=re.IGNORECASE,
)

LOW_VALUE_RE = re.compile(
    r"(лишн(?:ий|им) вес|завершени[еи] карьер|амбициозным заявлен|"
    r"поздравил|пошутил|отдохнул|опубликовал фото|соцсет|инстаграм|"
    r"жена|девушка|болельщица|форма на сезон|номер на футболке)",
    flags=re.IGNORECASE,
)

BETTING_NOISE_RE = re.compile(
    r"(ставк[аиу]|коэффициент|букмекер|прогноз\s+и\s+ставка|экспресс)",
    flags=re.IGNORECASE,
)


def title_has_score(title: str) -> bool:
    return bool(re.search(r"(^|[^\d])\d{1,2}[:–-]\d{1,2}([^\d]|$)", title or ""))


def has_team_separator(value: str) -> bool:
    value = value or ""
    return any(separator in value for separator in TEAM_SEPARATORS)


def is_direct_match_headline(item: RssItem) -> bool:
    title_blob = normalize_text(item.title)
    raw_title = item.title or ""

    if has_team_separator(raw_title):
        return True

    if title_has_score(raw_title):
        return True

    if any(word in title_blob for word in DIRECT_MATCH_WORDS):
        return True

    return False


def quality_score(item: RssItem, article_type: str) -> int:
    title_blob = normalize_text(item.title)
    full_blob = item_blob(item)
    raw_title = item.title or ""

    score = 0

    if is_direct_match_headline(item):
        score += 6

    if extract_event_key(raw_title):
        score += 5

    if title_has_score(raw_title) or title_has_score(item.summary):
        score += 4

    if any(comp in full_blob for comp in IMPORTANT_COMPETITIONS):
        score += 4

    if any(team in full_blob for team in IMPORTANT_TEAMS):
        score += 3

    if any(word in title_blob for word in ("финал", "полуфинал", "четвертьфинал", "плей-офф", "1/8", "1/16")):
        score += 4

    if article_type == "post_match" and any(word in full_blob for word in POST_KEYWORDS):
        score += 3

    if article_type == "pre_match" and any(word in full_blob for word in PRE_KEYWORDS):
        score += 3

    if QUOTE_NOISE_RE.search(raw_title):
        score -= 8

    if LOW_VALUE_RE.search(raw_title):
        score -= 7

    if BETTING_NOISE_RE.search(raw_title):
        score -= 12

    if QUOTE_NOISE_RE.search(raw_title) and not has_team_separator(raw_title) and not title_has_score(raw_title):
        score -= 10

    if article_type == "transfer":
        if any(keyword in full_blob for keyword in TRANSFER_KEYWORDS):
            score += 8
        if any(team in full_blob for team in IMPORTANT_TEAMS):
            score += 5
        if any(word in full_blob for word in ("инсайд", "инсайды", "слух", "слухи", "teamtalk", "milan news")):
            score += 3

    return score


def is_good_infopovod(item: RssItem, article_type: str) -> bool:
    score = quality_score(item, article_type)
    if article_type in ("pre_match", "post_match"):
        return score >= 8 and is_direct_match_headline(item)
    if article_type == "transfer":
        return score >= 6
    return False


def choose_rss_candidates(items: list[RssItem], article_type: str) -> list[RssItem]:
    if article_type == "transfer":
        candidates = [item for item in items if is_transfer_item(item)]
    elif article_type == "post_match":
        candidates = [item for item in items if is_post_item(item)]
    else:
        candidates = [item for item in items if is_pre_item(item)]

    candidates = [item for item in candidates if is_good_infopovod(item, article_type)]
    candidates.sort(key=lambda item: quality_score(item, article_type), reverse=True)
    return candidates


def get_breakdown_data_column(db) -> str:
    rows = db.execute(
        text(
            """
            select column_name
            from information_schema.columns
            where table_name = 'breakdowns'
              and column_name in ('data', 'data_json')
            """
        )
    ).fetchall()
    columns = {row[0] for row in rows}
    if "data_json" in columns:
        return "data_json"
    if "data" in columns:
        return "data"
    raise RuntimeError("breakdowns table has no data/data_json column")


def daily_published_count(db) -> int:
    data_column = get_breakdown_data_column(db)
    return int(
        db.execute(
            text(
                f"""
                select count(*)
                from breakdowns
                where status = 'published'
                  and coalesce({data_column}->>'content_source', '') = 'rss'
                  and coalesce({data_column}->>'article_type', '') in ('pre_match', 'post_match', 'transfer')
                  and created_at >= date_trunc('day', now())
                  and created_at < date_trunc('day', now()) + interval '1 day'
                """
            )
        ).scalar_one()
        or 0
    )


def daily_telegram_sent_count(db) -> int:
    data_column = get_breakdown_data_column(db)
    return int(
        db.execute(
            text(
                f"""
                select count(*)
                from breakdowns
                where status = 'published'
                  and coalesce({data_column}->>'content_source', '') = 'rss'
                  and coalesce({data_column}->>'telegram_sent_at', '') <> ''
                  and created_at >= date_trunc('day', now())
                  and created_at < date_trunc('day', now()) + interval '1 day'
                """
            )
        ).scalar_one()
        or 0
    )


def mark_telegram_sent(db, data_column: str, slug: str) -> None:
    db.execute(
        text(
            f"""
            update breakdowns
            set {data_column} = CAST(
                    jsonb_set(
                        CAST(coalesce({data_column}, '{{}}') AS jsonb),
                        '{{telegram_sent_at}}',
                        to_jsonb(CAST(now() AS text)),
                        true
                    ) AS json
                ),
                updated_at = now()
            where slug = :slug
            """
        ),
        {"slug": slug},
    )


def should_notify_telegram(article_type: str) -> bool:
    if article_type == "post_match" and not TELEGRAM_NOTIFY_POST:
        return False
    return article_type in ("pre_match", "transfer", "post_match")


def source_already_used(db, data_column: str, source_link: str) -> bool:
    return bool(
        db.execute(
            text(
                f"""
                select 1
                from breakdowns
                where status in ('published', 'draft')
                  and (
                    {data_column}->>'source_url' = :source_link
                    or {data_column}->>'source_hash' = :source_hash
                  )
                limit 1
                """
            ),
            {"source_link": source_link, "source_hash": text_hash(source_link)},
        ).fetchone()
    )


def event_has_article(db, data_column: str, event_key: str, article_type: str) -> bool:
    return bool(
        db.execute(
            text(
                f"""
                select 1
                from breakdowns
                where status in ('published', 'draft')
                  and coalesce({data_column}->>'event_key', '') = :event_key
                  and coalesce({data_column}->>'article_type', '') = :article_type
                limit 1
                """
            ),
            {"event_key": event_key, "article_type": article_type},
        ).fetchone()
    )


def pending_pre_articles(db, data_column: str, limit: int) -> list[Any]:
    return db.execute(
        text(
            f"""
            select id, slug, title, content, created_at, {data_column} as data
            from breakdowns pre
            where pre.status = 'published'
              and coalesce(pre.{data_column}->>'article_type', '') = 'pre_match'
              and coalesce(pre.{data_column}->>'content_source', '') = 'rss'
              and coalesce(pre.{data_column}->>'requires_post_match', 'false') = 'true'
              and coalesce(pre.{data_column}->>'post_slug', '') = ''
              and not exists (
                  select 1
                  from breakdowns post
                  where post.status in ('published', 'draft')
                    and coalesce(post.{data_column}->>'article_type', '') = 'post_match'
                    and (
                        coalesce(post.{data_column}->>'parent_pre_slug', '') = pre.slug
                        or (
                            coalesce(post.{data_column}->>'event_key', '') <> ''
                            and coalesce(post.{data_column}->>'event_key', '') = coalesce(pre.{data_column}->>'event_key', '')
                        )
                    )
              )
            order by pre.created_at asc
            limit :limit
            """
        ),
        {"limit": limit},
    ).fetchall()


def parse_jsonish(value: Any) -> dict[str, Any]:
    if not value: return {}
    if isinstance(value, dict): return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


SYSTEM_PROMPT = """
Ты — автор QuantBet. Пишешь на русском языке.

Стиль QuantBet:
дерзкий, наглый, умный, профессиональный, как спортивный аналитик на ТВ, который уже видел слишком много футбольного цирка.
Юмор — сухой, тонкий, с британской усталостью, но без клоунады.

Важно:
- Пиши оригинальную статью, а не пересказ и не рерайт чужого текста.
- RSS используется только как инфоповод и фактическая база.
- Не добавляй ссылку на источник и не называй источник в публичном тексте.
- Не выдумывай факты сверх входных данных.
- Не обещай прибыль, гарантии, верняки, точные прогнозы.
- Не используй букмекерский жаргон: ставка, коэффициент, букмекер, value, линия, CLV.
- Пиши живо: короткие абзацы, сильный ритм, без канцелярита.
- Telegram-ссылку оформи строго markdown-ссылкой: [Telegram-канал](https://t.me/bald_charlatan).
- Один раз мягко подтолкни читателя в терминал QuantBet.
- Один раз мягко подтолкни подписаться на Telegram-канал.
- Никаких ссылок на RSS-источник в content.
- Запрещено писать служебные строки и блоки: "Источник", "Источник:", "Что произошло", "Почему это важно", "Почему это стоит смотреть?", "Главный нерв", "Логичные сценарии", "Что дальше", "Контекст", "Вывод", "Итог".
- Не используй однотипную новостную структуру. Никаких блоков в стиле обычного СМИ.
- Не начинай абзацы как пресс-релиз. Пиши как авторская аналитическая колонка QuantBet.
- Источник RSS нельзя упоминать в тексте вообще. Он только внутренняя фактическая база.
- RSS — только сырьё. Итоговый текст должен быть полностью переписан под QuantBet: дерзко, нагло, профессионально, как сильный ТВ-аналитик с сухим английским юмором.
- Не пересказывай новость. Делай колонку: тезис, конфликт, тактическая/рыночная логика, риск, вывод.
- Не используй канцелярит, SEO-воду и одинаковые подзаголовки.
- Если фактов мало, честно обозначай границы данных, но не превращай текст в дисклеймер.

Формат ответа строго JSON:
{
  "title": "...",
  "excerpt": "...",
  "content": "markdown-текст статьи",
  "verdict": "короткий вывод",
  "seo_keywords": ["...", "..."]
}
""".strip()


ARTICLE_PROMPTS = {
    "pre_match": """
Тип статьи: PRE_MATCH.

Напиши разбор ДО матча или перед футбольным событием по RSS-инфоповоду.
Это не прогноз и не ставочный сигнал.

Раскрой:
1. Почему матч/событие заслуживает внимания.
2. Где главный нерв до стартового свистка.
3. Какие сценарии выглядят логичными по известному контексту.
4. Что нельзя утверждать без дополнительных данных.
5. Мягкий CTA в терминал QuantBet и [Telegram-канал](https://t.me/bald_charlatan).

Данные RSS:
{payload}
""",
    "post_match": """
Тип статьи: POST_MATCH.

Напиши разбор ПОСЛЕ матча или после футбольного события.
Главная идея: после финального свистка все умные, но QuantBet разбирает, что реально изменилось.

Раскрой:
1. Что произошло.
2. Почему результат/событие важно.
3. Какие выводы напрашиваются без театра заднего ума.
4. Что ещё нельзя утверждать без дополнительных данных.
5. Мягкий CTA в терминал QuantBet и [Telegram-канал](https://t.me/bald_charlatan).

Данные RSS и связь с PRE-статьёй:
{payload}
""",
    "transfer": """
Тип статьи: TRANSFER.

Напиши SEO-статью о футбольном трансферном инфоповоде.
Это не инсайд от QuantBet, а аналитическая колонка по RSS-инфоповоду.

Раскрой:
1. В чём суть трансферного сюжета.
2. Почему клубу/игроку это может быть важно.
3. Какие риски и вопросы остаются.
4. Почему трансферы часто выглядят умнее в пресс-релизе, чем на поле.
5. Мягкий CTA в терминал QuantBet и [Telegram-канал](https://t.me/bald_charlatan).

Данные RSS:
{payload}
""",
}


def extract_json_from_llm(content: str) -> dict[str, Any]:
    content = content.strip()
    content = re.sub(r"^```(?:json)?\s*", "", content)
    content = re.sub(r"\s*```$", "", content)

    try:
        parsed = json.loads(content)
        if isinstance(parsed, dict):
            return sanitize_article(parsed)
    except Exception:
        pass

    match = re.search(r"\{.*\}", content, flags=re.DOTALL)
    if match:
        parsed = json.loads(match.group(0))
        if isinstance(parsed, dict):
            return sanitize_article(parsed)

    raise ValueError("LLM returned non-JSON content")


def call_openrouter(user_prompt: str) -> dict[str, Any] | None:
    api_key = getattr(settings, "OPENROUTER_API_KEY", "") or os.getenv("OPENROUTER_API_KEY", "")
    if not api_key:
        return None

    payload = {
        "model": DEFAULT_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.82,
        "max_tokens": 2200,
        "response_format": {"type": "json_object"},
    }

    request = urllib.request.Request(
        OPENROUTER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": os.getenv("PUBLIC_SITE_URL", "https://quantbet.ru"),
            "X-Title": "QuantBet",
        },
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=90) as response:
        raw = response.read().decode("utf-8")
        data = json.loads(raw)

    content = data["choices"][0]["message"]["content"]
    return extract_json_from_llm(content)


def sanitize_article(article: dict[str, Any]) -> dict[str, Any]:
    def clean(value: Any) -> Any:
        if isinstance(value, str):
            value = value.replace("Telegram: https://t.me/bald_charlatan", "[Telegram-канал](https://t.me/bald_charlatan)")
            value = value.replace("Telegram-канал: https://t.me/bald_charlatan", "[Telegram-канал](https://t.me/bald_charlatan)")
            value = re.sub(r"https?://(www\.)?(championat|sports|sovsport|sport-express|football24)[^\s)]+", "", value, flags=re.IGNORECASE)
            value = re.sub(r"\s+([,.!?;:])", r"\1", value)
            value = re.sub(r" {2,}", " ", value)
            value = re.sub(r"\n{3,}", "\n\n", value)
            return value.strip()
        if isinstance(value, list):
            return [clean(item) for item in value if clean(item)]
        if isinstance(value, dict):
            return {key: clean(item) for key, item in value.items()}
        return value

    cleaned = clean(article)
    content = str(cleaned.get("content") or "").strip()
    if TELEGRAM_URL not in content:
        content = f"{content}\n\nБольше таких разборов — в терминале QuantBet и в [Telegram-канал]({TELEGRAM_URL}).".strip()

    return {
        "title": str(cleaned.get("title") or "Разбор QuantBet").strip()[:500],
        "excerpt": str(cleaned.get("excerpt") or "").strip()[:500],
        "content": content,
        "verdict": str(cleaned.get("verdict") or "").strip()[:500],
        "seo_keywords": cleaned.get("seo_keywords") if isinstance(cleaned.get("seo_keywords"), list) else ["QuantBet", "футбол"],
    }


def fallback_article(article_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    source_title = payload.get("source_title") or payload.get("title") or "футбольный инфоповод"
    if article_type == "post_match":
        title = f"{source_title}: разбор после события без заднего умничания"
        lead = "После финального свистка футбольный мир внезапно становится академией ясновидения. Удивительно удобно."
    elif article_type == "transfer":
        title = f"{source_title}: трансферный разбор QuantBet"
        lead = "Трансферные новости любят выглядеть как шахматы. Иногда это шахматы. Иногда — просто дорогое домино в красивом пиджаке."
    else:
        title = f"{source_title}: разбор перед матчем QuantBet"
        lead = "Перед матчем всегда шумно. Кто-то продаёт уверенность, кто-то продаёт эмоции. QuantBet предпочитает сначала включить голову."

    content = f"## {title}\n\n{lead}\n\nИнфоповод простой: {source_title}. Мы не будем делать вид, что из одной новости можно достать всю правду о футболе.\n\n### Вывод QuantBet\nИстория заслуживает внимания, но требует холодной головы.\n\nБольше живых разборов смотри в терминале QuantBet. Короткие заметки без позы пророка — в [Telegram-канал]({TELEGRAM_URL})."

    return sanitize_article({
        "title": title,
        "excerpt": f"QuantBet разбирает футбольный инфоповод: {source_title}.",
        "content": content,
        "verdict": "Инфоповод важен, но выводы должны быть аккуратнее шума вокруг него.",
        "seo_keywords": ["QuantBet", "футбол", "разбор", source_title[:80]],
    })


def build_payload(item: RssItem, article_type: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    event_key = fallback_event_key(item)
    payload = {
        "article_type": article_type,
        "source_title": item.title,
        "source_summary": item.summary,
        "source_name": item.source_name,
        "source_url": item.link,
        "source_hash": text_hash(item.link),
        "published_at": item.published_at,
        "event_key": event_key,
        "telegram_url": TELEGRAM_URL,
    }
    if extra: payload.update(extra)
    return payload


def generate_article(article_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    prompt = ARTICLE_PROMPTS[article_type].format(payload=json.dumps(payload, ensure_ascii=False, indent=2))
    try:
        llm_article = call_openrouter(prompt)
        if llm_article: return llm_article
    except Exception as exc:
        logger.error(f"LLM article generation failed: {exc}")
    return fallback_article(article_type, payload)


def notify_telegram(slug: str, title: str, excerpt: str) -> bool:
    token = os.getenv("TG_BOT_TOKEN")
    chat_id = os.getenv("TG_CHAT_ID")
    if not token or not chat_id:
        logger.warning("No TG_BOT_TOKEN or TG_CHAT_ID, skipping Telegram notification.")
        return False

    article_url = f"https://quantbet.ru/breakdowns/{slug}"
    # Используем HTML парсинг, чтобы не ломалось форматирование на спецсимволах
    message = f"⚡️ <b>{html.escape(title)}</b>\n\n{html.escape(excerpt)}\n\n<a href=\'{article_url}\'>Читать полный разбор</a>"

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }

    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            logger.info(f"Telegram notification sent for {slug}")
            return True
    except Exception as e:
        logger.error(f"Failed to send Telegram notification: {e}")
        return False


def notify_indexnow(slug: str) -> bool:
    """Push URL to IndexNow (Bing + Yandex) for instant indexing. Soft-fail."""
    key = os.getenv("INDEXNOW_KEY", "quantbet-indexnow-key-777")
    host = os.getenv("PUBLIC_SITE_HOST", "quantbet.ru")
    article_url = f"https://{host}/breakdowns/{slug}"
    payload = {
        "host": host,
        "key": key,
        "keyLocation": f"https://{host}/{key}.txt",
        "urlList": [article_url],
    }
    try:
        req = urllib.request.Request(
            "https://api.indexnow.org/indexnow",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            code = response.getcode()
            logger.info(f"IndexNow pinged for {slug}: HTTP {code}")
            return 200 <= code < 300
    except Exception as e:
        logger.warning(f"IndexNow ping failed for {slug}: {e}")
        return False


def maybe_notify_telegram(
    db,
    data_column: str,
    article_type: str,
    slug: str,
    title: str,
    excerpt: str,
    tg_sent_today: int,
    tg_sent_run: int,
) -> tuple[bool, int, int]:
    """Send TG only within daily/run caps. Returns (sent, tg_sent_today, tg_sent_run)."""
    if not should_notify_telegram(article_type):
        logger.info(f"Telegram skipped for {slug}: type={article_type}")
        return False, tg_sent_today, tg_sent_run
    if tg_sent_today >= DAILY_TELEGRAM_MAX:
        logger.info(f"Telegram skipped for {slug}: daily cap {DAILY_TELEGRAM_MAX}")
        return False, tg_sent_today, tg_sent_run
    if tg_sent_run >= TELEGRAM_PER_RUN_MAX:
        logger.info(f"Telegram skipped for {slug}: per-run cap {TELEGRAM_PER_RUN_MAX}")
        return False, tg_sent_today, tg_sent_run

    ok = notify_telegram(slug, title, excerpt)
    if ok:
        mark_telegram_sent(db, data_column, slug)
        return True, tg_sent_today + 1, tg_sent_run + 1
    return False, tg_sent_today, tg_sent_run


def insert_breakdown(db, data_column: str, article_type: str, payload: dict[str, Any], article: dict[str, Any]) -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    source_hash = payload.get("source_hash") or text_hash(payload.get("source_url") or payload.get("source_title") or date_part)
    event_key = payload.get("event_key") or f"rss-{source_hash}"

    base_slug = slugify(f"{article_type}-{payload.get('source_title') or article.get('title')}-{date_part}")
    slug = f"{base_slug}-{source_hash}"

    data = {
        "article_type": article_type,
        "content_source": "rss",
        "source_name": payload.get("source_name"),
        "source_url": payload.get("source_url"),
        "source_hash": source_hash,
        "source_title": payload.get("source_title"),
        "published_at": payload.get("published_at"),
        "event_key": event_key,
        "verdict": article.get("verdict"),
        "seo_keywords": article.get("seo_keywords", []),
        "telegram_url": TELEGRAM_URL,
    }

    if article_type == "pre_match":
        # post-match follow-up only for real match headlines, not every quote/news
        data["requires_post_match"] = bool(payload.get("requires_post_match", False))
        data["post_slug"] = None
    elif article_type == "post_match":
        data["requires_post_match"] = False
        data["parent_pre_slug"] = payload.get("parent_pre_slug")
        data["parent_pre_title"] = payload.get("parent_pre_title")
    else:
        data["requires_post_match"] = False

    inserted = db.execute(
        text(
            f"""
            insert into breakdowns (match_id, slug, title, content, {data_column}, status, created_at, updated_at)
            values (null, :slug, :title, :content, cast(:data as json), 'published', now(), now())
            on conflict (slug) do nothing
            returning slug
            """
        ),
        {
            "slug": slug,
            "title": article["title"],
            "content": article["content"],
            "data": json.dumps(data, ensure_ascii=False),
        },
    ).fetchone()

    if not inserted:
        logger.info(f"Skip duplicate slug (already exists): {slug}")
        return None

    if article_type == "post_match" and payload.get("parent_pre_slug"):
        db.execute(
            text(
                f"""
                update breakdowns
                set {data_column} = CAST(jsonb_set(CAST({data_column} AS jsonb), '{{post_slug}}', to_jsonb(CAST(:post_slug AS text))) AS json),
                    updated_at = now()
                where slug = :parent_pre_slug
                """
            ),
            {"post_slug": slug, "parent_pre_slug": payload["parent_pre_slug"]},
        )

    return slug


def find_related_post_item(items: list[RssItem], pre_data: dict[str, Any]) -> RssItem | None:
    source_title_raw = str(pre_data.get("source_title") or pre_data.get("parent_pre_title") or "")
    source_title = normalize_text(source_title_raw)

    generic_re = re.compile(
        r"(расписани|результат|сетка|все пары|главное к утру|главные новости|"
        r"другие игры|матчи 1/8|матчи 1/16|стартует|кто с кем сыграет)",
        flags=re.IGNORECASE,
    )

    if generic_re.search(source_title_raw): return None

    pre_direct_event = extract_event_key(source_title_raw)
    if not pre_direct_event: return None

    event_tokens = [token for token in pre_direct_event.split("-") if len(token) >= 3]

    if len(event_tokens) < 2 or len(event_tokens) > 5: return None

    post_items = [item for item in items if is_post_item(item)]

    for item in post_items:
        item_event = extract_event_key(item.title)
        if item_event and item_event == pre_direct_event:
            return item

    for item in post_items:
        blob = item_blob(item)
        if all(token in blob for token in event_tokens):
            return item

    return None


def run_post(limit: int, dry_run: bool) -> int:
    """Post-match follow-up for pre articles with requires_post_match=true.

    Product rule: if there was a pre-match breakdown for a match, there must be a post.
    1) Prefer a real related RSS item
    2) Else after 6h create a careful fallback post
    Telegram: post is OFF by default (BREAKDOWNS_TELEGRAM_NOTIFY_POST=0) to avoid
    announcing the same story twice; articles still go to the site.
    """
    with SessionLocal() as db:
        data_column = get_breakdown_data_column(db)
        today_count = daily_published_count(db)
        remaining = max(0, min(limit, DAILY_MAX_ARTICLES - today_count))
        if remaining <= 0:
            logger.info(f"Post-match skipped: daily article cap reached ({DAILY_MAX_ARTICLES})")
            return 0

        items = load_rss_items()
        pending = pending_pre_articles(db, data_column, max(limit * 4, 16))
        tg_sent_today = daily_telegram_sent_count(db)
        tg_sent_run = 0
        created = 0

        for pre in pending:
            if created >= remaining:
                break

            pre_data = parse_jsonish(pre.data)
            item = find_related_post_item(items, pre_data)
            used_fallback = False

            if item:
                if source_already_used(db, data_column, item.link):
                    continue
                payload = build_payload(
                    item,
                    "post_match",
                    {
                        "parent_pre_slug": pre.slug,
                        "parent_pre_title": pre.title,
                        "event_key": pre_data.get("event_key") or fallback_event_key(item),
                    },
                )
            else:
                created_at = getattr(pre, "created_at", None)
                age_hours = 999.0
                if created_at:
                    if getattr(created_at, "tzinfo", None) is None:
                        created_at = created_at.replace(tzinfo=timezone.utc)
                    age_hours = (datetime.now(timezone.utc) - created_at).total_seconds() / 3600

                # wait a bit so post is truly "after", not a same-hour clone
                if age_hours < 6:
                    continue

                source_title = pre_data.get("source_title") or pre.title
                fallback_source = f"post-fallback:{pre.slug}"
                # unique per parent pre — one fallback post max
                if source_already_used(db, data_column, fallback_source):
                    continue

                payload = {
                    "article_type": "post_match",
                    "source_title": f"{source_title}: что изменилось после матча",
                    "source_summary": (
                        "Отдельный RSS-материал после матча не найден. "
                        "Нужно написать осторожный post-match разбор на основе pre-контекста."
                    ),
                    "source_name": "QuantBet fallback",
                    "source_url": fallback_source,
                    "source_hash": text_hash(fallback_source),
                    "published_at": datetime.now(timezone.utc).isoformat(),
                    "event_key": pre_data.get("event_key") or f"pre-{pre.slug}",
                    "parent_pre_slug": pre.slug,
                    "parent_pre_title": pre.title,
                    "telegram_url": TELEGRAM_URL,
                }
                used_fallback = True

            if event_has_article(db, data_column, payload["event_key"], "post_match"):
                continue

            article = generate_article("post_match", payload)

            if dry_run:
                created += 1
                continue

            slug = insert_breakdown(db, data_column, "post_match", payload, article)
            if not slug:
                continue
            notify_indexnow(slug)  # instant push to Yandex/Bing (soft-fail)

            logger.info(
                f"Created RSS post_match breakdown: {slug} | fallback={used_fallback}"
            )

            # TG for post only if explicitly enabled; still respects daily/run caps
            _, tg_sent_today, tg_sent_run = maybe_notify_telegram(
                db,
                data_column,
                "post_match",
                slug,
                article.get("title", ""),
                article.get("excerpt", ""),
                tg_sent_today,
                tg_sent_run,
            )
            created += 1

        if not dry_run:
            db.commit()
        return created


def run_pre(limit: int, dry_run: bool) -> int:
    with SessionLocal() as db:
        data_column = get_breakdown_data_column(db)
        today_count = daily_published_count(db)
        remaining = max(0, min(limit, DAILY_MAX_ARTICLES - today_count))

        if remaining <= 0:
            logger.info(f"Pre-match skipped: daily article cap reached ({DAILY_MAX_ARTICLES})")
            return 0

        items = load_rss_items()
        match_candidates = choose_rss_candidates(items, "pre_match")
        transfer_candidates = choose_rss_candidates(items, "transfer")

        transfer_target = min(DAILY_TRANSFER_MIN, remaining, len(transfer_candidates))
        pre_target = max(0, remaining - transfer_target)

        candidates: list[tuple[str, RssItem]] = []
        candidates.extend(("pre_match", item) for item in match_candidates[:pre_target])
        candidates.extend(("transfer", item) for item in transfer_candidates[:transfer_target])
        candidates.extend(("pre_match", item) for item in match_candidates[pre_target:])
        candidates.extend(("transfer", item) for item in transfer_candidates[transfer_target:])

        tg_sent_today = daily_telegram_sent_count(db)
        tg_sent_run = 0
        created = 0

        for article_type, item in candidates:
            if created >= remaining:
                break

            payload = build_payload(item, article_type)
            if article_type == "pre_match":
                payload["requires_post_match"] = bool(
                    is_direct_match_headline(item) or has_team_separator(item.title)
                )

            if source_already_used(db, data_column, item.link):
                continue
            if event_has_article(db, data_column, payload["event_key"], article_type):
                continue

            article = generate_article(article_type, payload)

            if dry_run:
                created += 1
                continue

            slug = insert_breakdown(db, data_column, article_type, payload, article)
            if not slug:
                continue
            notify_indexnow(slug)  # instant push to Yandex/Bing (soft-fail)

            logger.info(f"Created RSS {article_type} breakdown: {slug}")
            _, tg_sent_today, tg_sent_run = maybe_notify_telegram(
                db,
                data_column,
                article_type,
                slug,
                article.get("title", ""),
                article.get("excerpt", ""),
                tg_sent_today,
                tg_sent_run,
            )
            created += 1

        if not dry_run:
            db.commit()
        return created


def cleanup(dry_run: bool) -> int:
    with SessionLocal() as db:
        delete_sql = """
            WITH published_to_delete AS (SELECT id FROM (SELECT id, row_number() OVER (ORDER BY created_at DESC, id DESC) AS rn FROM breakdowns WHERE status = 'published') t WHERE rn > 20000),
            archived_to_delete AS (SELECT id FROM (SELECT id, row_number() OVER (ORDER BY created_at DESC, id DESC) AS rn FROM breakdowns WHERE status = 'archived') t WHERE rn > 100),
            trash_to_delete AS (SELECT id FROM breakdowns WHERE status IN ('draft', 'failed', 'test') AND created_at < now() - interval '7 days'),
            ids AS (SELECT id FROM published_to_delete UNION SELECT id FROM archived_to_delete UNION SELECT id FROM trash_to_delete)
            DELETE FROM breakdowns WHERE id IN (SELECT id FROM ids)
        """
        result = db.execute(text(delete_sql))
        db.commit()
        return int(result.rowcount or 0)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["pre", "post", "cleanup", "all"], default="pre")
    parser.add_argument("--limit", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.mode == "pre": created = run_pre(args.limit, args.dry_run)
    elif args.mode == "post": created = run_post(args.limit, args.dry_run)
    elif args.mode == "cleanup": created = cleanup(args.dry_run)
    else:
        created = run_post(args.limit, args.dry_run)
        created += run_pre(args.limit, args.dry_run)
        created += cleanup(args.dry_run)

    print(json.dumps({"mode": args.mode, "processed": created, "dry_run": args.dry_run}, ensure_ascii=False))

if __name__ == "__main__":
    main()
