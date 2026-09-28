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
DAILY_MAX_ARTICLES = int(os.getenv("BREAKDOWNS_DAILY_MAX", "4"))
RSS_TIMEOUT_SECONDS = int(os.getenv("BREAKDOWNS_RSS_TIMEOUT", "20"))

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
    "трансфер", "переход", "аренда", "контракт", "подписал", "подписала",
    "перешёл", "перешел", "перешла", "интересуется", "купить", "продать",
    "новичок", "сделка", "зарплата", "агент", "клуб хочет",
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

    # Если заголовок чисто цитатный и не является прямым матчевым заголовком — почти всегда мусор для SEO-разборов.
    if QUOTE_NOISE_RE.search(raw_title) and not has_team_separator(raw_title) and not title_has_score(raw_title):
        score -= 10

    # Трансферы оставляем только если это реально большой клуб/игрок, иначе они не должны забивать матчевые разборы.
    if article_type == "transfer":
        score -= 3
        if any(team in full_blob for team in IMPORTANT_TEAMS):
            score += 4

    return score


def is_good_infopovod(item: RssItem, article_type: str) -> bool:
    score = quality_score(item, article_type)

    if article_type in ("pre_match", "post_match"):
        return score >= 8 and is_direct_match_headline(item)

    if article_type == "transfer":
        return score >= 9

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
    return int(
        db.execute(
            text(
                """
                select count(*)
                from breakdowns
                where status = 'published'
                  and created_at >= date_trunc('day', now())
                  and created_at < date_trunc('day', now()) + interval '1 day'
                """
            )
        ).scalar_one()
        or 0
    )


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
            select id, slug, title, content, {data_column} as data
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
    if not value:
        return {}
    if isinstance(value, dict):
        return value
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
        logger.warning("OPENROUTER_API_KEY is empty; using local fallback article")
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
            value = re.sub(r"\[[^\]]*Telegram[^\]]*\]\(\[Telegram-канал\]\(https://t\.me/bald_charlatan\)\)", "[Telegram-канал](https://t.me/bald_charlatan)", value, flags=re.IGNORECASE)
            value = re.sub(r"\[Telegram-канал\]\(\[Telegram-канал\]\(https://t\.me/bald_charlatan\)\)", "[Telegram-канал](https://t.me/bald_charlatan)", value, flags=re.IGNORECASE)
            value = re.sub(r"\[[^\]]*Telegram[^\]]*\]\(\[Telegram-канал\]\(https://t\.me/bald_charlatan\)\)", "[Telegram-канал](https://t.me/bald_charlatan)", value, flags=re.IGNORECASE)
            value = re.sub(r"\[Telegram-канал\]\(\[Telegram-канал\]\(https://t\.me/bald_charlatan\)\)", "[Telegram-канал](https://t.me/bald_charlatan)", value, flags=re.IGNORECASE)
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
    if TELEGRAM_URL in content and "[Telegram-канал]" not in content:
        content = content.replace(TELEGRAM_URL, f"[Telegram-канал]({TELEGRAM_URL})")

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

    content = f"""## {title}

{lead}

Инфоповод простой: {source_title}. Мы не будем делать вид, что из одной новости можно достать всю правду о футболе. Это было бы слишком удобно, а футбол, к сожалению для ленивых, не обязан быть удобным.

### Что здесь важно

В этой истории интересен не только заголовок, а контекст вокруг него: ожидания, давление, возможный рисунок событий и то, как быстро футбольная публика превращает нюанс в приговор.

### Где нужна осторожность

RSS даёт инфоповод, но не даёт полного досье. Поэтому без выдуманных травм, тайных разговоров в раздевалке и прочей дешёвой телепатии. Если факта нет во входных данных, мы не притворяемся, что он пришёл к нам во сне.

### Вывод QuantBet

История заслуживает внимания, но требует холодной головы. В футболе слишком много шума, чтобы принимать его за анализ.

Больше живых разборов смотри в терминале QuantBet. Короткие заметки без позы пророка — в [Telegram-канал]({TELEGRAM_URL}).
"""

    return sanitize_article(
        {
            "title": title,
            "excerpt": f"QuantBet разбирает футбольный инфоповод: {source_title}. Без гарантий, без истерики, с холодной головой.",
            "content": content,
            "verdict": "Инфоповод важен, но выводы должны быть аккуратнее шума вокруг него.",
            "seo_keywords": ["QuantBet", "футбол", "разбор", source_title[:80]],
        }
    )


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
    if extra:
        payload.update(extra)
    return payload


def generate_article(article_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    prompt = ARTICLE_PROMPTS[article_type].format(payload=json.dumps(payload, ensure_ascii=False, indent=2))

    try:
        llm_article = call_openrouter(prompt)
        if llm_article:
            return llm_article
    except Exception as exc:
        logger.error(f"LLM article generation failed: {exc}")

    return fallback_article(article_type, payload)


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
        data["requires_post_match"] = True
        data["post_slug"] = None
    elif article_type == "post_match":
        data["requires_post_match"] = False
        data["parent_pre_slug"] = payload.get("parent_pre_slug")
        data["parent_pre_title"] = payload.get("parent_pre_title")
    else:
        data["requires_post_match"] = False

    db.execute(
        text(
            f"""
            insert into breakdowns (match_id, slug, title, content, {data_column}, status, created_at, updated_at)
            values (null, :slug, :title, :content, cast(:data as json), 'published', now(), now())
            on conflict (slug) do nothing
            """
        ),
        {
            "slug": slug,
            "title": article["title"],
            "content": article["content"],
            "data": json.dumps(data, ensure_ascii=False),
        },
    )

    if article_type == "post_match" and payload.get("parent_pre_slug"):
        db.execute(
            text(
                f"""
                update breakdowns
                set {data_column} = jsonb_set({data_column}::jsonb, '{{post_slug}}', to_jsonb(cast(:post_slug as text)))::json,
                    updated_at = now()
                where slug = :parent_pre_slug
                """
            ),
            {"post_slug": slug, "parent_pre_slug": payload["parent_pre_slug"]},
        )

    return slug


def find_related_post_item(items: list[RssItem], pre_data: dict[str, Any]) -> RssItem | None:
    event_key = pre_data.get("event_key")
    source_title = normalize_text(pre_data.get("source_title") or pre_data.get("parent_pre_title") or "")

    post_items = [item for item in items if is_post_item(item)]
    for item in post_items:
        if event_key and fallback_event_key(item) == event_key:
            return item

    pre_words = {word for word in source_title.split() if len(word) >= 4}
    if not pre_words:
        return post_items[0] if post_items else None

    best_item = None
    best_score = 0
    for item in post_items:
        item_words = {word for word in item_blob(item).split() if len(word) >= 4}
        score = len(pre_words & item_words)
        if score > best_score:
            best_score = score
            best_item = item

    return best_item if best_score >= 2 else None


def run_post(limit: int, dry_run: bool) -> int:
    with SessionLocal() as db:
        data_column = get_breakdown_data_column(db)
        items = load_rss_items()
        pending = pending_pre_articles(db, data_column, limit)

        created = 0
        for pre in pending:
            pre_data = parse_jsonish(pre.data)
            item = find_related_post_item(items, pre_data)

            if item:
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
                logger.info(f"Skip post_match for {pre.slug}: no high-quality related RSS result found")
                continue

            if event_has_article(db, data_column, payload["event_key"], "post_match"):
                continue

            article = generate_article("post_match", payload)

            if dry_run:
                print(json.dumps({"payload": payload, "article": article}, ensure_ascii=False, indent=2))
                created += 1
                continue

            slug = insert_breakdown(db, data_column, "post_match", payload, article)
            logger.info(f"Created RSS post_match breakdown: {slug}")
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
            logger.info(f"Daily breakdown cap reached: {today_count}/{DAILY_MAX_ARTICLES}")
            return 0

        items = load_rss_items()
        match_candidates = choose_rss_candidates(items, "pre_match")
        transfer_candidates = choose_rss_candidates(items, "transfer")

        candidates: list[tuple[str, RssItem]] = [("pre_match", item) for item in match_candidates]
        if not candidates:
            candidates = [("transfer", item) for item in transfer_candidates]

        created = 0
        for article_type, item in candidates:
            if created >= remaining:
                break

            payload = build_payload(item, article_type)

            if source_already_used(db, data_column, item.link):
                continue

            if article_type == "pre_match" and event_has_article(db, data_column, payload["event_key"], "pre_match"):
                continue

            article = generate_article(article_type, payload)

            if dry_run:
                print(json.dumps({"payload": payload, "article": article}, ensure_ascii=False, indent=2))
                created += 1
                continue

            slug = insert_breakdown(db, data_column, article_type, payload, article)
            logger.info(f"Created RSS {article_type} breakdown: {slug}")
            created += 1

        if not dry_run:
            db.commit()

        return created


def cleanup(dry_run: bool) -> int:
    with SessionLocal() as db:
        if dry_run:
            count = db.execute(
                text(
                    """
                    select count(*)
                    from breakdowns
                    where status in ('draft', 'failed', 'test')
                      and created_at < now() - interval '7 days'
                    """
                )
            ).scalar_one()
            print(json.dumps({"would_delete": count}, ensure_ascii=False, indent=2))
            return int(count)

        result = db.execute(
            text(
                """
                delete from breakdowns
                where status in ('draft', 'failed', 'test')
                  and created_at < now() - interval '7 days'
                """
            )
        )
        db.commit()
        deleted = int(result.rowcount or 0)
        logger.info(f"Cleanup removed {deleted} non-SEO breakdowns")
        return deleted


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["pre", "post", "cleanup", "all"], default="pre")
    parser.add_argument("--limit", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.mode == "pre":
        created = run_pre(args.limit, args.dry_run)
    elif args.mode == "post":
        created = run_post(args.limit, args.dry_run)
    elif args.mode == "cleanup":
        created = cleanup(args.dry_run)
    else:
        created = run_post(args.limit, args.dry_run)
        created += run_pre(args.limit, args.dry_run)
        created += cleanup(args.dry_run)

    print(json.dumps({"mode": args.mode, "processed": created, "dry_run": args.dry_run}, ensure_ascii=False))


if __name__ == "__main__":
    main()
