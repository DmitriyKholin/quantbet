import json
import os
import urllib.request
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

from sqlalchemy.orm import Session

from src.db.database import SessionLocal
from src.db.models import SeoGenerationLog, SeoPage
from src.utils.logger import logger
from src.utils.time_utils import utc_now



def notify_indexnow_batch(urls):
    """Push URLs to IndexNow (Bing + Yandex) for instant indexing. Soft-fail, batch."""
    if not urls:
        return False
    key = os.getenv("INDEXNOW_KEY", "quantbet-indexnow-key-777")
    host = os.getenv("PUBLIC_SITE_HOST", "quantbet.ru")
    payload = {
        "host": host,
        "key": key,
        "keyLocation": f"https://{host}/{key}.txt",
        "urlList": urls[:10000],
    }
    try:
        req = urllib.request.Request(
            "https://api.indexnow.org/indexnow",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as response:
            code = response.getcode()
            logger.info(f"IndexNow batch pinged {len(urls)} URLs: HTTP {code}")
            return 200 <= code < 300
    except Exception as e:
        logger.warning(f"IndexNow batch failed ({len(urls)} urls): {e}")
        return False


def _json_safe(value: Any) -> Any:
    try:
        return json.loads(json.dumps(value, ensure_ascii=False, default=str))
    except Exception:
        return value


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(float(value))
    except Exception:
        return default


def _safe_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    return bool(value)


def _truncate(text: Any, max_len: int) -> str:
    value = str(text or "").strip()
    if len(value) <= max_len:
        return value
    return value[: max_len - 1].rstrip() + "…"


HUB_SEO_OVERRIDES: Dict[str, Dict[str, str]] = {
    "/world-cup-2026": {
        "title": "ЧМ-2026: прогнозы, коэффициенты и аналитика турнира",
        "h1": "ЧМ-2026: аналитика, сборные и матчи",
        "description": "Чемпионат мира 2026 на QuantBet: модельные прогнозы, fair odds, value-сценарии, обзоры сборных и обновляемая аналитика матчей турнира.",
        "intro": "Раздел ЧМ-2026 объединяет турнирную аналитику QuantBet: сборные, матчи, вероятности модели, fair odds и value-сценарии. Страница обновляется автоматически по мере появления новых данных, коэффициентов и прогнозов.",
    },
    "/world-cup-2026/predictions": {
        "title": "Прогнозы на ЧМ-2026: модельные вероятности и разбор матчей",
        "h1": "Прогнозы на ЧМ-2026",
        "description": "Прогнозы на матчи ЧМ-2026 от QuantBet: вероятности модели, fair odds, рыночные коэффициенты, value-сигналы и аналитика футбольного контекста.",
        "intro": "На странице прогнозов ЧМ-2026 собраны модельные оценки QuantBet по матчам турнира. Мы сравниваем вероятности с линией букмекеров, считаем fair odds и выделяем ситуации, где рынок может расходиться с расчетной ценой.",
    },
    "/world-cup-2026/odds": {
        "title": "Коэффициенты ЧМ-2026: fair odds, движение линии и рынок",
        "h1": "Коэффициенты ЧМ-2026",
        "description": "Анализ коэффициентов ЧМ-2026: fair odds, implied probability, движение линии, сравнение рынка с модельными вероятностями QuantBet.",
        "intro": "Раздел коэффициентов ЧМ-2026 показывает, как рыночная линия соотносится с модельной оценкой QuantBet. Главный фокус — implied probability, fair odds, движение коэффициентов и возможные расхождения между рынком и моделью.",
    },
    "/world-cup-2026/value-bets": {
        "title": "Value bets на ЧМ-2026: поиск перевеса в коэффициентах",
        "h1": "Value bets на ЧМ-2026",
        "description": "Value bets на ЧМ-2026: автоматический поиск расхождений между коэффициентами букмекеров и вероятностями модели QuantBet.",
        "intro": "Страница value bets по ЧМ-2026 помогает отслеживать матчи, где расчетная вероятность QuantBet выше implied probability рынка. Такие ситуации не гарантируют результат, но могут указывать на потенциальный перевес в линии.",
    },
    "/world-cup-2026/matches": {
        "title": "Матчи ЧМ-2026: календарь, прогнозы и модельная аналитика",
        "h1": "Матчи ЧМ-2026",
        "description": "Матчи ЧМ-2026 на QuantBet: календарь, модельные вероятности, fair odds, коэффициенты и обновляемая аналитика перед играми.",
        "intro": "Раздел матчей ЧМ-2026 собирает игровые страницы турнира с прогнозами, коэффициентами, fair odds и контекстом. Данные обновляются автоматически после пересчета модели и обновления линии.",
    },
    "/world-cup-2026/teams": {
        "title": "Сборные ЧМ-2026: участники, рейтинги и аналитика",
        "h1": "Сборные ЧМ-2026",
        "description": "Сборные ЧМ-2026 на QuantBet: участники турнира, модельная аналитика команд, ближайшие матчи, fair odds и value-сценарии.",
        "intro": "Страница сборных ЧМ-2026 объединяет командные профили, ближайшие матчи и модельную аналитику QuantBet. Для каждой сборной система может показывать вероятности, fair odds, контекст турнира и потенциальные value-сценарии.",
    },
    "/world-cup-2026/groups": {
        "title": "Группы ЧМ-2026: расклады, сборные и аналитика",
        "h1": "Группы ЧМ-2026",
        "description": "Группы ЧМ-2026: турнирные расклады, сборные, календарь матчей и обновляемая аналитика QuantBet.",
        "intro": "Раздел групп ЧМ-2026 предназначен для турнирного контекста: состав групп, расклады, календарь и аналитика сборных. Контент обновляется по мере появления новых данных о турнире и матчах.",
    },
    "/champions-league/predictions": {
        "title": "Прогнозы на Лигу чемпионов: матчи, вероятности и аналитика",
        "h1": "Прогнозы на Лигу чемпионов",
        "description": "Прогнозы на матчи Лиги чемпионов: модельные вероятности QuantBet, fair odds, коэффициенты, value-сигналы и аналитика футбольного рынка.",
        "intro": "Раздел прогнозов Лиги чемпионов показывает модельные оценки QuantBet по матчам турнира. Мы сравниваем вероятности с рыночными коэффициентами, считаем fair odds и выделяем потенциальные value-сценарии.",
    },
    "/champions-league/odds": {
        "title": "Коэффициенты Лиги чемпионов: fair odds и движение линии",
        "h1": "Коэффициенты Лиги чемпионов",
        "description": "Анализ коэффициентов Лиги чемпионов: fair odds, implied probability, движение линии и сравнение рынка с моделью QuantBet.",
        "intro": "Страница коэффициентов Лиги чемпионов помогает оценивать, как рынок меняет цену на исходы матчей. QuantBet сравнивает implied probability с модельными вероятностями и показывает расхождения в линии.",
    },
    "/champions-league/value-bets": {
        "title": "Value bets Лиги чемпионов: поиск перевеса в линии",
        "h1": "Value bets Лиги чемпионов",
        "description": "Value bets на матчи Лиги чемпионов: автоматический поиск расхождений между рынком и модельными вероятностями QuantBet.",
        "intro": "Раздел value bets Лиги чемпионов фокусируется на ситуациях, где коэффициент рынка выше расчетной fair price модели QuantBet. Это аналитический сигнал, а не гарантия исхода матча.",
    },
    "/champions-league/matches": {
        "title": "Матчи Лиги чемпионов: прогнозы, коэффициенты и аналитика",
        "h1": "Матчи Лиги чемпионов",
        "description": "Матчи Лиги чемпионов на QuantBet: прогнозы, коэффициенты, fair odds, value-сигналы и обновляемый модельный разбор.",
        "intro": "Раздел матчей Лиги чемпионов собирает игровые страницы с вероятностями модели, коэффициентами, fair odds и контекстом рынка. Данные обновляются автоматически после пересчета прогнозов.",
    },
}


def _hub_override(entry: Dict[str, Any]) -> Optional[Dict[str, str]]:
    url = str(entry.get("url") or "").strip()
    title = str(entry.get("title") or entry.get("name") or "").strip()

    if url in HUB_SEO_OVERRIDES:
        return HUB_SEO_OVERRIDES[url]

    # Fallback на случай, если entry пришел только с title.
    for item in HUB_SEO_OVERRIDES.values():
        if title and title.lower() == item.get("title", "").lower():
            return item

    legacy_title_map = {
        "World Cup 2026 Teams": HUB_SEO_OVERRIDES["/world-cup-2026/teams"],
        "Champions League Matches": HUB_SEO_OVERRIDES["/champions-league/matches"],
        "Champions League Value Bets": HUB_SEO_OVERRIDES["/champions-league/value-bets"],
        "Champions League Odds Analysis": HUB_SEO_OVERRIDES["/champions-league/odds"],
        "Champions League Predictions": HUB_SEO_OVERRIDES["/champions-league/predictions"],
    }
    return legacy_title_map.get(title)


def _value_summary(match: Dict[str, Any]) -> str:
    best = match.get("best_value") or {}
    label = best.get("label") or best.get("outcome") or "лучший исход"
    edge = best.get("edge_pct")

    if best.get("has_value") and edge is not None:
        return f"На текущей линии модель отмечает потенциальное value по рынку {label}: расчетный edge около {edge}%."

    return "На текущей линии устойчивого value по основным исходам модель не выделяет; рынок близок к расчетной справедливой цене."


def _match_title(match: Dict[str, Any]) -> str:
    match_name = match.get("match_name") or "Football match"
    return f"{match_name}: прогноз, fair odds и value-разбор"


def _match_description(match: Dict[str, Any]) -> str:
    match_name = match.get("match_name") or "матчу"
    league = match.get("league_name") or "футболу"
    best = match.get("best_value") or {}
    label = best.get("label") or best.get("outcome")
    edge = best.get("edge_pct")
    if best.get("has_value") and label and edge is not None:
        value_part = f" Модель выделяет потенциальное value по рынку {label} (edge ~{edge}%)."
    else:
        value_part = " По основным исходам устойчивого value модель не выделяет."
    return _truncate(
        f"Прогноз QuantBet на {match_name} ({league}): вероятности 1X2, fair odds и рыночные коэффициенты.{value_part}",
        300,
    )


def _match_intro(match: Dict[str, Any]) -> str:
    match_name = match.get("match_name") or "этот матч"
    league = match.get("league_name") or "выбранный турнир"
    probs = match.get("probabilities") or {}
    fair = match.get("fair_odds") or {}

    value_line = _value_summary(match)
    return (
        f"Разбор матча {match_name} ({league}) от модели QuantBet. "
        f"Мы сравниваем модельные вероятности с рыночной линией и считаем fair odds по каждому исходу. "
        f"Оценка модели: победа хозяев {probs.get('home', '—')}%, ничья {probs.get('draw', '—')}%, победа гостей {probs.get('away', '—')}%. "
        f"Справедливые коэффициенты (fair odds): П1 {fair.get('home', '—')}, X {fair.get('draw', '—')}, П2 {fair.get('away', '—')}. "
        f"{value_line}"
    )


def _match_faq(match: Dict[str, Any]) -> List[Dict[str, str]]:
    match_name = match.get("match_name") or "этого матча"
    probs = match.get("probabilities") or {}
    ph = probs.get("home", "—")
    pd = probs.get("draw", "—")
    pa = probs.get("away", "—")
    value_line = _value_summary(match)
    best = match.get("best_value") or {}
    label = best.get("label") or best.get("outcome")
    has_value = bool(best.get("has_value"))

    if has_value and label:
        value_q = f"Есть ли value в матче {match_name}?"
        value_a = value_line
    else:
        value_q = f"Какой исход выделяет модель в матче {match_name}?"
        value_a = value_line

    return [
        {
            "question": f"Каков прогноз QuantBet на {match_name}?",
            "answer": (
                f"Модель оценивает вероятности исходов так: победа хозяев {ph}%, "
                f"ничья {pd}%, победа гостей {pa}%. На их основе рассчитываются fair odds "
                f"для сравнения с рыночной линией. Это аналитика, а не гарантия результата."
            ),
        },
        {
            "question": value_q,
            "answer": value_a,
        },
        {
            "question": "Что такое fair odds?",
            "answer": "Fair odds — это справедливый коэффициент, рассчитанный из вероятности модели без букмекерской маржи. Его удобно сравнивать с доступной рыночной ценой.",
        },
    ]


def _match_links(match: Dict[str, Any]) -> List[Dict[str, str]]:
    links: List[Dict[str, str]] = []
    league_slug = match.get("league_slug")
    home = match.get("home_team")
    away = match.get("away_team")

    if league_slug:
        links.append({"title": "Движение линии по лиге", "url": f"/league/{league_slug}/odds-movement"})
    if home:
        links.append({"title": f"{home}: value bets", "url": f"/team/{_slugify_local(home)}/value-bets"})
    if away:
        links.append({"title": f"{away}: value bets", "url": f"/team/{_slugify_local(away)}/value-bets"})
    links.append({"title": "Прогнозы на футбол", "url": "/predictions/football"})
    links.append({"title": "Калькулятор value bet", "url": "/tools/value-bet-calculator"})
    return links


def _team_title(team_name: str) -> str:
    return f"{team_name}: value bets, прогнозы и модельная аналитика"


def _team_description(team_name: str, matches_count: int, value_candidates: int) -> str:
    return _truncate(
        f"Автоматическая SEO-страница QuantBet по команде {team_name}: ближайшие матчи, вероятности модели, fair odds, движение коэффициентов и value-кандидаты. Матчей в выборке: {matches_count}, value-кандидатов: {value_candidates}.",
        300,
    )


def _team_intro(team_name: str, matches_count: int, value_candidates: int) -> str:
    return (
        f"Раздел по команде {team_name} обновляется автоматически из прогнозов QuantBet. "
        f"На странице агрегируются ближайшие матчи команды, модельные вероятности, fair odds и признаки value. "
        f"Сейчас в выборке {matches_count} матчей, из них {value_candidates} имеют положительное расхождение модели с рынком."
    )


def _league_title(league_name: str) -> str:
    return f"{league_name}: odds movement, fair odds и value-сигналы"


def _league_description(league_name: str, matches_count: int, value_candidates: int) -> str:
    return _truncate(
        f"Автоматическая SEO-страница QuantBet по лиге {league_name}: матчи, движение линии, вероятности модели, fair odds и поиск value. Матчей: {matches_count}, value-кандидатов: {value_candidates}.",
        300,
    )


def _league_intro(league_name: str, matches_count: int, value_candidates: int) -> str:
    return (
        f"Страница лиги {league_name} собирает актуальные матчи из модели QuantBet и обновляется по расписанию. "
        f"Мы показываем, где рынок заметно расходится с расчетными вероятностями, какие матчи имеют движение линии и где возможен value. "
        f"Сейчас в выборке {matches_count} матчей, value-кандидатов: {value_candidates}."
    )


def _hub_title(entry: Dict[str, Any]) -> str:
    override = _hub_override(entry)
    if override:
        return override["title"]
    return str(entry.get("title") or entry.get("name") or "Футбольная аналитика QuantBet")


def _hub_h1(entry: Dict[str, Any]) -> str:
    override = _hub_override(entry)
    if override:
        return override.get("h1") or override["title"]
    return _hub_title(entry)


def _hub_description(entry: Dict[str, Any]) -> str:
    override = _hub_override(entry)
    if override:
        return _truncate(override["description"], 300)

    title = _hub_title(entry)
    return _truncate(
        f"{title}: прогнозы, коэффициенты, fair odds, value-сигналы и обновляемая футбольная аналитика QuantBet.",
        300,
    )


def _hub_intro(entry: Dict[str, Any]) -> str:
    override = _hub_override(entry)
    if override:
        return override["intro"]

    title = _hub_title(entry)
    return (
        f"{title} — обновляемая аналитическая страница QuantBet. "
        f"Контент формируется на основе матчей, коэффициентов, модельных вероятностей, fair odds "
        f"и правил защиты от thin content. Материал носит информационный характер и не является гарантией исхода."
    )

def _basic_faq(entity_name: str) -> List[Dict[str, str]]:
    return [
        {
            "question": f"Как формируется страница {entity_name}?",
            "answer": "Контент генерируется автоматически из базы матчей, коэффициентов, модельных вероятностей и расчетов fair odds/value.",
        },
        {
            "question": "Это прогноз или рекомендация ставки?",
            "answer": "Это аналитический материал. QuantBet показывает вероятности и расхождения с рынком, но не гарантирует исход события.",
        },
        {
            "question": "Как часто обновляются данные?",
            "answer": "Данные обновляются фоновым scheduler после обновления матчей, коэффициентов и прогнозов.",
        },
    ]


def _has_min_content(
    *,
    title: str,
    description: str,
    intro: str,
    data: Dict[str, Any],
    requested_indexable: bool,
) -> bool:
    if not requested_indexable:
        return False
    if len(title.strip()) < 20:
        return False
    if len(description.strip()) < 80:
        return False
    entity_type = data.get("_entity_type")

    # Hub-страницы имеют короткий intro, но являются полноценными посадочными страницами:
    # /world-cup-2026/*, /champions-league/*
    if entity_type in {"world_cup_hub", "champions_league_hub", "index"}:
        return True

    if len(intro.strip()) < 180:
        return False
    if entity_type == "match":
        match_data = data.get("match") or data
        probs = match_data.get("probabilities") or {}
        return any(probs.get(key) is not None for key in ("home", "draw", "away"))

    if entity_type in {"team", "league"}:
        summary = data.get("summary") or {}
        return _safe_int(summary.get("matches_count"), 0) > 0

    return True


def _upsert_page(
    db: Session,
    *,
    slug: str,
    entity_type: str,
    url: str,
    title: str,
    description: str,
    h1: str,
    intro: str,
    plain_explanation: str,
    faq_json: List[Dict[str, str]],
    links_json: List[Dict[str, str]],
    data_json: Dict[str, Any],
    canonical: str,
    requested_indexable: bool,
    seo_score: int,
) -> bool:
    now = utc_now()
    data_json = dict(data_json or {})
    data_json["_entity_type"] = entity_type

    indexable = _has_min_content(
        title=title,
        description=description,
        intro=intro,
        data=data_json,
        requested_indexable=requested_indexable,
    )
    status = "published" if indexable else "noindex"

    page = (
        db.query(SeoPage)
        .filter(SeoPage.entity_type == entity_type, SeoPage.slug == slug)
        .first()
    )

    created = False
    if not page:
        page = SeoPage(entity_type=entity_type, slug=slug, created_at=now)
        db.add(page)
        created = True

    page.url = url
    page.title = title
    page.description = description
    page.h1 = h1
    page.intro = intro
    page.plain_explanation = plain_explanation
    page.faq_json = _json_safe(faq_json)
    page.links_json = _json_safe(links_json)
    page.data_json = _json_safe(data_json)
    page.canonical = canonical
    page.status = status
    page.indexable = indexable
    page.seo_score = seo_score
    page.last_generated_at = now
    page.updated_at = now

    return created


def _slugify_local(value: Any) -> str:
    # Локальный fallback, чтобы service не зависел от приватных функций router на верхнем уровне.
    import re
    import unicodedata

    text = str(value or "").strip().lower()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9а-яё]+", "-", text, flags=re.IGNORECASE)
    text = re.sub(r"-+", "-", text).strip("-")
    return text or "item"


def _iter_index_entries(index: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    for group in ("matches", "teams", "leagues"):
        for entry in index.get(group) or []:
            item = dict(entry)
            item["_group"] = group
            yield item

    for section_name in ("world_cup", "champions_league"):
        section = index.get(section_name) or {}
        for group in ("pages", "teams", "matches"):
            for entry in section.get(group) or []:
                item = dict(entry)
                item["_group"] = group
                item["_section"] = section_name
                yield item


def _cache_index(db: Session, index: Dict[str, Any]) -> int:
    title = "QuantBet programmatic SEO index"
    description = "Автоматический индекс SEO-страниц QuantBet: матчи, команды, лиги, турниры, прогнозы, коэффициенты и value-разборы."
    intro = "Технический SEO-index QuantBet обновляется автоматически и используется для sitemap, внутренних ссылок и контроля индексируемых страниц."

    _upsert_page(
        db,
        slug="programmatic-index",
        entity_type="index",
        url="/seo/programmatic-index",
        title=title,
        description=description,
        h1=title,
        intro=intro,
        plain_explanation=intro,
        faq_json=_basic_faq("programmatic SEO index"),
        links_json=[
            {"title": "Прогнозы", "url": "/predictions"},
            {"title": "Футбольные прогнозы", "url": "/predictions/football"},
            {"title": "Инструменты", "url": "/tools"},
        ],
        data_json={"index": index},
        canonical="/seo/programmatic-index",
        requested_indexable=False,
        seo_score=100,
    )
    return 1


def generate_seo_cache(db: Optional[Session] = None) -> Dict[str, Any]:
    """
    Генерирует и сохраняет SEO-контент в seo_pages.

    Важно:
    - текущие публичные SEO endpoints продолжают работать как раньше;
    - этот слой добавляет persistent cache и защиту от thin content;
    - scheduler вызывает эту функцию после обновления прогнозов и отдельно по расписанию.
    """
    owns_session = db is None
    session = db or SessionLocal()
    started_at = utc_now()
    pages_total = 0
    pages_created = 0
    created_urls: list = []
    pages_updated = 0
    errors: List[str] = []
    seen_urls: set[str] = set()

    try:
        from src.api.routers import seo as seo_router

        index = seo_router.get_programmatic_index(session)
        pages_total += _cache_index(session, index)

        for entry in _iter_index_entries(index):
            try:
                group = entry.get("_group")
                section = entry.get("_section")
                slug = entry.get("slug")
                url = entry.get("url") or ""
                requested_indexable = _safe_bool(entry.get("indexable"), True)
                seo_score = _safe_int(entry.get("seo_score"), 0)

                if not slug or not url:
                    continue

                # Один и тот же публичный URL может попадать в несколько SEO-секций:
                # например обычный /team/{slug}/value-bets и Champions League team,
                # или /match/{slug} и champions_league.matches. В БД url уникальный,
                # поэтому в рамках одной генерации сохраняем первый полноценный вариант,
                # а дубли пропускаем без ошибки.
                if url in seen_urls:
                    continue
                seen_urls.add(url)

                if group == "matches":
                    try:
                        match = seo_router.get_match_page(slug, session)
                    except Exception:
                        continue

                    entity_type = "match"
                    if section == "world_cup":
                        entity_type = "world_cup_match"
                    elif section == "champions_league":
                        entity_type = "champions_league_match"

                    title = _match_title(match)
                    description = _match_description(match)
                    intro = _match_intro(match)
                    plain = match.get("plain_explanation") or _value_summary(match)

                    created = _upsert_page(
                        session,
                        slug=slug,
                        entity_type=entity_type,
                        url=url,
                        title=title,
                        description=description,
                        h1=title,
                        intro=intro,
                        plain_explanation=plain,
                        faq_json=_match_faq(match),
                        links_json=_match_links(match),
                        data_json={"match": match, "index_entry": entry},
                        canonical=url,
                        requested_indexable=requested_indexable,
                        seo_score=seo_score,
                    )

                elif group == "teams":
                    team_name = entry.get("name") or entry.get("title") or slug.replace("-", " ").title()

                    try:
                        if section == "world_cup":
                            page = seo_router.get_team_value_page(slug, session)
                            entity_type = "world_cup_team"
                            url = entry.get("url") or f"/world-cup-2026/team/{slug}"
                        else:
                            page = seo_router.get_team_value_page(slug, session)
                            entity_type = "team"
                    except Exception:
                        page = {
                            "team_slug": slug,
                            "team_name": team_name,
                            "matches": [],
                            "summary": {"matches_count": 0, "value_candidates": 0},
                        }
                        entity_type = "world_cup_team" if section == "world_cup" else "team"

                    summary = page.get("summary") or {}
                    matches_count = _safe_int(summary.get("matches_count"), 0)
                    value_candidates = _safe_int(summary.get("value_candidates"), 0)

                    title = _team_title(page.get("team_name") or team_name)
                    description = _team_description(page.get("team_name") or team_name, matches_count, value_candidates)
                    intro = _team_intro(page.get("team_name") or team_name, matches_count, value_candidates)

                    created = _upsert_page(
                        session,
                        slug=slug,
                        entity_type=entity_type,
                        url=url,
                        title=title,
                        description=description,
                        h1=title,
                        intro=intro,
                        plain_explanation=intro,
                        faq_json=_basic_faq(page.get("team_name") or team_name),
                        links_json=[
                            {"title": "Прогнозы на футбол", "url": "/predictions/football"},
                            {"title": "Value betting guide", "url": "/guides/what-is-value-betting"},
                            {"title": "Калькулятор value bet", "url": "/tools/value-bet-calculator"},
                        ],
                        data_json={"team_page": page, "summary": summary, "index_entry": entry},
                        canonical=url,
                        requested_indexable=requested_indexable,
                        seo_score=seo_score,
                    )

                elif group == "leagues":
                    try:
                        page = seo_router.get_league_odds_page(slug, session)
                    except Exception:
                        page = {
                            "league_slug": slug,
                            "league_name": entry.get("name") or slug.replace("-", " ").title(),
                            "matches": [],
                            "summary": {"matches_count": 0, "value_candidates": 0},
                        }

                    league_name = page.get("league_name") or entry.get("name") or slug.replace("-", " ").title()
                    summary = page.get("summary") or {}
                    matches_count = _safe_int(summary.get("matches_count"), 0)
                    value_candidates = _safe_int(summary.get("value_candidates"), 0)

                    title = _league_title(league_name)
                    description = _league_description(league_name, matches_count, value_candidates)
                    intro = _league_intro(league_name, matches_count, value_candidates)

                    created = _upsert_page(
                        session,
                        slug=slug,
                        entity_type="league",
                        url=url,
                        title=title,
                        description=description,
                        h1=title,
                        intro=intro,
                        plain_explanation=intro,
                        faq_json=_basic_faq(league_name),
                        links_json=[
                            {"title": "Прогнозы на футбол", "url": "/predictions/football"},
                            {"title": "Odds analysis", "url": "/betting/odds-analysis"},
                            {"title": "Fair odds calculator", "url": "/betting/fair-odds-calculator"},
                        ],
                        data_json={"league_page": page, "summary": summary, "index_entry": entry},
                        canonical=url,
                        requested_indexable=requested_indexable,
                        seo_score=seo_score,
                    )

                else:
                    entity_type = "hub"
                    if section == "world_cup":
                        entity_type = "world_cup_hub"
                    elif section == "champions_league":
                        entity_type = "champions_league_hub"

                    title = _hub_title(entry)
                    description = _hub_description(entry)
                    intro = _hub_intro(entry)

                    created = _upsert_page(
                        session,
                        slug=slug,
                        entity_type=entity_type,
                        url=url,
                        title=title,
                        description=description,
                        h1=title,
                        intro=intro,
                        plain_explanation=intro,
                        faq_json=_basic_faq(title),
                        links_json=[
                            {"title": "Прогнозы", "url": "/predictions"},
                            {"title": "Инструменты", "url": "/tools"},
                            {"title": "База знаний", "url": "/guides/what-is-value-betting"},
                        ],
                        data_json={"index_entry": entry},
                        canonical=url,
                        requested_indexable=requested_indexable,
                        seo_score=seo_score,
                    )

                pages_total += 1
                if created:
                    pages_created += 1
                    if url:
                        created_urls.append(url)
                else:
                    pages_updated += 1

            except Exception as entry_error:
                errors.append(str(entry_error)[:500])
                logger.warning(f"SEO cache: failed to process entry {entry}: {entry_error}")

        finished_at = utc_now()
        log = SeoGenerationLog(
            started_at=started_at,
            finished_at=finished_at,
            status="success" if not errors else "partial_success",
            pages_total=pages_total,
            pages_created=pages_created,
            pages_updated=pages_updated,
            errors_json=_json_safe(errors[:50]),
            created_at=finished_at,
        )
        session.add(log)
        session.commit()

        # IndexNow: instant push of new SEO pages (soft-fail)
        try:
            if created_urls:
                _host = os.getenv("PUBLIC_SITE_HOST", "quantbet.ru")
                _abs = [u if u.startswith("http") else "https://" + _host + u for u in created_urls]
                notify_indexnow_batch(_abs)
        except Exception as _e:
            logger.warning("IndexNow ping skipped: " + str(_e))

        result = {
            "status": log.status,
            "pages_total": pages_total,
            "pages_created": pages_created,
            "pages_updated": pages_updated,
            "errors_count": len(errors),
            "started_at": started_at.isoformat(),
            "finished_at": finished_at.isoformat(),
        }
        logger.info(f"✅ SEO cache generated: {result}")
        return result

    except Exception as exc:
        session.rollback()
        finished_at = utc_now()
        try:
            log = SeoGenerationLog(
                started_at=started_at,
                finished_at=finished_at,
                status="failed",
                pages_total=pages_total,
                pages_created=pages_created,
                pages_updated=pages_updated,
                errors_json=[str(exc)[:1000]],
                created_at=finished_at,
            )
            session.add(log)
            session.commit()
        except Exception:
            session.rollback()

        logger.error(f"❌ SEO cache generation failed: {exc}")
        raise

    finally:
        if owns_session:
            session.close()


# Optimized override.
# Previous implementation could be too slow because it called match/team/league endpoints repeatedly.
# This version builds normalized prediction maps once and then generates pages from the index.
def generate_seo_cache(db: Optional[Session] = None) -> Dict[str, Any]:
    owns_session = db is None
    session = db or SessionLocal()
    started_at = utc_now()
    pages_total = 0
    pages_created = 0
    created_urls: list = []
    pages_updated = 0
    errors: List[str] = []
    seen_urls: set[str] = set()

    try:
        from src.api.routers import seo as seo_router

        index = seo_router.get_programmatic_index(session)
        pages_total += _cache_index(session, index)

        predictions = seo_router._get_predictions()[:800]
        normalized_by_slug: Dict[str, Dict[str, Any]] = {}

        for pred in predictions:
            try:
                normalized = seo_router._normalize_prediction(pred)
                slug = normalized.get("slug")
                if slug:
                    normalized_by_slug[slug] = normalized
            except Exception as exc:
                errors.append(f"normalize: {str(exc)[:300]}")

        team_stats: Dict[str, Dict[str, Any]] = {}
        league_stats: Dict[str, Dict[str, Any]] = {}

        for match in normalized_by_slug.values():
            best = match.get("best_value") or {}
            has_value = bool(best.get("has_value"))

            for team_name in (match.get("home_team"), match.get("away_team")):
                if not team_name:
                    continue
                team_slug = _slugify_local(team_name)
                row = team_stats.setdefault(
                    team_slug,
                    {
                        "name": team_name,
                        "matches_count": 0,
                        "value_candidates": 0,
                        "matches": [],
                    },
                )
                row["matches_count"] += 1
                if has_value:
                    row["value_candidates"] += 1
                if len(row["matches"]) < 20:
                    row["matches"].append(match)

            league_slug = match.get("league_slug") or _slugify_local(match.get("league_name") or "league")
            league_code = str(match.get("league_code") or "").upper()
            league_key = league_slug
            row = league_stats.setdefault(
                league_key,
                {
                    "slug": league_slug,
                    "code": league_code,
                    "name": match.get("league_name") or league_slug.replace("-", " ").title(),
                    "matches_count": 0,
                    "value_candidates": 0,
                    "matches": [],
                },
            )
            row["matches_count"] += 1
            if has_value:
                row["value_candidates"] += 1
            if len(row["matches"]) < 30:
                row["matches"].append(match)

        for entry in _iter_index_entries(index):
            try:
                group = entry.get("_group")
                section = entry.get("_section")
                slug = entry.get("slug")
                url = entry.get("url") or ""
                requested_indexable = _safe_bool(entry.get("indexable"), True)
                seo_score = _safe_int(entry.get("seo_score"), 0)

                if not slug or not url:
                    continue

                if url in seen_urls:
                    continue
                seen_urls.add(url)

                if group == "matches":
                    match = normalized_by_slug.get(slug)
                    if not match:
                        continue

                    entity_type = "match"
                    if section == "world_cup":
                        entity_type = "world_cup_match"
                    elif section == "champions_league":
                        entity_type = "champions_league_match"

                    title = _match_title(match)
                    description = _match_description(match)
                    intro = _match_intro(match)
                    plain = match.get("plain_explanation") or _value_summary(match)

                    created = _upsert_page(
                        session,
                        slug=slug,
                        entity_type=entity_type,
                        url=url,
                        title=title,
                        description=description,
                        h1=title,
                        intro=intro,
                        plain_explanation=plain,
                        faq_json=_match_faq(match),
                        links_json=_match_links(match),
                        data_json={"match": match, "index_entry": entry},
                        canonical=url,
                        requested_indexable=requested_indexable,
                        seo_score=seo_score,
                    )

                elif group == "teams":
                    team_name = entry.get("name") or slug.replace("-", " ").title()
                    stats = team_stats.get(
                        slug,
                        {
                            "name": team_name,
                            "matches_count": 0,
                            "value_candidates": 0,
                            "matches": [],
                        },
                    )

                    entity_type = "world_cup_team" if section == "world_cup" else "team"
                    summary = {
                        "matches_count": _safe_int(stats.get("matches_count"), 0),
                        "value_candidates": _safe_int(stats.get("value_candidates"), 0),
                    }

                    title = _team_title(stats.get("name") or team_name)
                    description = _team_description(stats.get("name") or team_name, summary["matches_count"], summary["value_candidates"])
                    intro = _team_intro(stats.get("name") or team_name, summary["matches_count"], summary["value_candidates"])

                    created = _upsert_page(
                        session,
                        slug=slug,
                        entity_type=entity_type,
                        url=url,
                        title=title,
                        description=description,
                        h1=title,
                        intro=intro,
                        plain_explanation=intro,
                        faq_json=_basic_faq(stats.get("name") or team_name),
                        links_json=[
                            {"title": "Прогнозы на футбол", "url": "/predictions/football"},
                            {"title": "Value betting guide", "url": "/guides/what-is-value-betting"},
                            {"title": "Калькулятор value bet", "url": "/tools/value-bet-calculator"},
                        ],
                        data_json={
                            "team_page": {
                                "team_slug": slug,
                                "team_name": stats.get("name") or team_name,
                                "matches": stats.get("matches") or [],
                                "summary": summary,
                            },
                            "summary": summary,
                            "index_entry": entry,
                        },
                        canonical=url,
                        requested_indexable=requested_indexable,
                        seo_score=seo_score,
                    )

                elif group == "leagues":
                    league_name = entry.get("name") or slug.replace("-", " ").title()
                    stats = league_stats.get(
                        slug,
                        {
                            "slug": slug,
                            "code": entry.get("code"),
                            "name": league_name,
                            "matches_count": 0,
                            "value_candidates": 0,
                            "matches": [],
                        },
                    )

                    summary = {
                        "matches_count": _safe_int(stats.get("matches_count"), 0),
                        "value_candidates": _safe_int(stats.get("value_candidates"), 0),
                    }

                    title = _league_title(stats.get("name") or league_name)
                    description = _league_description(stats.get("name") or league_name, summary["matches_count"], summary["value_candidates"])
                    intro = _league_intro(stats.get("name") or league_name, summary["matches_count"], summary["value_candidates"])

                    created = _upsert_page(
                        session,
                        slug=slug,
                        entity_type="league",
                        url=url,
                        title=title,
                        description=description,
                        h1=title,
                        intro=intro,
                        plain_explanation=intro,
                        faq_json=_basic_faq(stats.get("name") or league_name),
                        links_json=[
                            {"title": "Прогнозы на футбол", "url": "/predictions/football"},
                            {"title": "Odds analysis", "url": "/betting/odds-analysis"},
                            {"title": "Fair odds calculator", "url": "/betting/fair-odds-calculator"},
                        ],
                        data_json={
                            "league_page": {
                                "league_slug": slug,
                                "league_code": stats.get("code") or entry.get("code"),
                                "league_name": stats.get("name") or league_name,
                                "matches": stats.get("matches") or [],
                                "summary": summary,
                            },
                            "summary": summary,
                            "index_entry": entry,
                        },
                        canonical=url,
                        requested_indexable=requested_indexable,
                        seo_score=seo_score,
                    )

                else:
                    entity_type = "hub"
                    if section == "world_cup":
                        entity_type = "world_cup_hub"
                    elif section == "champions_league":
                        entity_type = "champions_league_hub"

                    title = _hub_title(entry)
                    description = _hub_description(entry)
                    intro = _hub_intro(entry)

                    created = _upsert_page(
                        session,
                        slug=slug,
                        entity_type=entity_type,
                        url=url,
                        title=title,
                        description=description,
                        h1=title,
                        intro=intro,
                        plain_explanation=intro,
                        faq_json=_basic_faq(title),
                        links_json=[
                            {"title": "Прогнозы", "url": "/predictions"},
                            {"title": "Инструменты", "url": "/tools"},
                            {"title": "База знаний", "url": "/guides/what-is-value-betting"},
                        ],
                        data_json={"index_entry": entry},
                        canonical=url,
                        requested_indexable=requested_indexable,
                        seo_score=seo_score,
                    )

                pages_total += 1
                if created:
                    pages_created += 1
                    if url:
                        created_urls.append(url)
                else:
                    pages_updated += 1

            except Exception as entry_error:
                errors.append(str(entry_error)[:500])
                logger.warning(f"SEO cache optimized: failed to process entry {entry}: {entry_error}")

        finished_at = utc_now()
        log = SeoGenerationLog(
            started_at=started_at,
            finished_at=finished_at,
            status="success" if not errors else "partial_success",
            pages_total=pages_total,
            pages_created=pages_created,
            pages_updated=pages_updated,
            errors_json=_json_safe(errors[:50]),
            created_at=finished_at,
        )
        session.add(log)
        session.commit()

        result = {
            "status": log.status,
            "pages_total": pages_total,
            "pages_created": pages_created,
            "pages_updated": pages_updated,
            "errors_count": len(errors),
            "started_at": started_at.isoformat(),
            "finished_at": finished_at.isoformat(),
        }
        logger.info(f"✅ SEO cache generated optimized: {result}")
        return result

    except Exception as exc:
        session.rollback()
        finished_at = utc_now()

        try:
            log = SeoGenerationLog(
                started_at=started_at,
                finished_at=finished_at,
                status="failed",
                pages_total=pages_total,
                pages_created=pages_created,
                pages_updated=pages_updated,
                errors_json=[str(exc)[:1000]],
                created_at=finished_at,
            )
            session.add(log)
            session.commit()
        except Exception:
            session.rollback()

        logger.error(f"❌ SEO cache optimized generation failed: {exc}")
        raise

    finally:
        if owns_session:
            session.close()
