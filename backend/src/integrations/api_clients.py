import html
import os
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

import requests
from openai import OpenAI
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config import settings
from src.integrations.championat_news import get_championat_match_news
from src.utils.logger import logger


def get_retry_session(retries=3, backoff_factor=1):
    session = requests.Session()
    retry = Retry(
        total=retries,
        backoff_factor=backoff_factor,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "OPTIONS"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


class NewsAPIClient:
    _cache = {}
    _cache_time = {}
    _quota_exceeded = False

    TEAM_ALIASES = {
        "manchester united": ["Manchester United", "Man United", "Man Utd", "Manchester Utd", "MUFC"],
        "man utd": ["Manchester United", "Man United", "Man Utd", "Manchester Utd", "MUFC"],
        "chelsea": ["Chelsea", "Chelsea FC"],
        "liverpool": ["Liverpool", "Liverpool FC"],
        "arsenal": ["Arsenal", "Arsenal FC"],
        "manchester city": ["Manchester City", "Man City", "MCFC"],
        "man city": ["Manchester City", "Man City", "MCFC"],
        "tottenham": ["Tottenham", "Tottenham Hotspur", "Spurs"],
        "spurs": ["Tottenham", "Tottenham Hotspur", "Spurs"],
        "newcastle": ["Newcastle", "Newcastle United"],
        "aston villa": ["Aston Villa", "Villa"],
        "real madrid": ["Real Madrid", "Real Madrid CF", "Madrid"],
        "barcelona": ["Barcelona", "FC Barcelona", "Barca", "FC Barcelona"],
        "atletico madrid": ["Atletico Madrid", "Atlético Madrid", "Atleti"],
        "girona": ["Girona", "Girona FC"],
        "rcd mallorca": ["RCD Mallorca", "Mallorca", "Real Mallorca"],
        "mallorca": ["RCD Mallorca", "Mallorca", "Real Mallorca"],
        "athletic club": ["Athletic Club", "Athletic Bilbao"],
        "athletic bilbao": ["Athletic Club", "Athletic Bilbao"],
        "real sociedad": ["Real Sociedad", "Sociedad"],
        "sevilla": ["Sevilla", "Sevilla FC"],
        "valencia": ["Valencia", "Valencia CF"],
        "villarreal": ["Villarreal", "Villarreal CF"],
        "real betis": ["Real Betis", "Betis"],
        "osasuna": ["Osasuna", "CA Osasuna"],
        "getafe": ["Getafe", "Getafe CF"],
        "celta vigo": ["Celta Vigo", "Celta"],
        "las palmas": ["Las Palmas", "UD Las Palmas"],
        "inter": ["Inter", "Inter Milan", "Internazionale"],
        "ac milan": ["AC Milan", "Milan"],
        "juventus": ["Juventus", "Juve"],
        "napoli": ["Napoli", "SSC Napoli"],
        "roma": ["Roma", "AS Roma"],
        "lazio": ["Lazio", "SS Lazio"],
        "atalanta": ["Atalanta", "Atalanta BC"],
        "bayern": ["Bayern", "Bayern Munich", "FC Bayern", "FC Bayern München"],
        "bayern munich": ["Bayern", "Bayern Munich", "FC Bayern", "FC Bayern München"],
        "bayer leverkusen": ["Bayer Leverkusen", "Leverkusen"],
        "borussia dortmund": ["Borussia Dortmund", "Dortmund", "BVB"],
        "psg": ["PSG", "Paris Saint-Germain", "Paris SG"],
        "paris saint-germain": ["PSG", "Paris Saint-Germain", "Paris SG"],
    }

    SPORTSMOLE_TEAM_SLUGS = {
        "arsenal": "arsenal",
        "aston villa": "aston-villa",
        "bournemouth": "bournemouth",
        "brentford": "brentford",
        "brighton": "brighton-and-hove-albion",
        "brighton & hove albion": "brighton-and-hove-albion",
        "burnley": "burnley",
        "burnley fc": "burnley",
        "chelsea": "chelsea",
        "crystal palace": "crystal-palace",
        "everton": "everton",
        "fulham": "fulham",
        "leeds": "leeds-united",
        "leeds united": "leeds-united",
        "leeds united fc": "leeds-united",
        "liverpool": "liverpool",
        "manchester city": "man-city",
        "man city": "man-city",
        "manchester united": "man-utd",
        "man united": "man-utd",
        "man utd": "man-utd",
        "newcastle": "newcastle-united",
        "newcastle united": "newcastle-united",
        "nottingham forest": "nottingham-forest",
        "southampton": "southampton",
        "tottenham": "tottenham-hotspur",
        "tottenham hotspur": "tottenham-hotspur",
        "spurs": "tottenham-hotspur",
        "west ham": "west-ham-united",
        "west ham united": "west-ham-united",
        "wolves": "wolverhampton-wanderers",
        "wolverhampton": "wolverhampton-wanderers",
        "wolverhampton wanderers": "wolverhampton-wanderers",
        "sunderland": "sunderland",
        "sheffield united": "sheffield-united",
        "norwich": "norwich-city",
        "norwich city": "norwich-city",
        "watford": "watford",
        "leicester": "leicester-city",
        "leicester city": "leicester-city",
        "ipswich": "ipswich-town",
        "ipswich town": "ipswich-town",
    }

    GOOGLE_NEWS_ENABLED_DEFAULT = "1"
    GOOGLE_NEWS_TTL_SECONDS = 7200
    NEWS_LOOKBACK_DAYS = 10
    MAX_ARTICLES_TOTAL = 16

    def __init__(self):
        self.session = get_retry_session(retries=1, backoff_factor=0.5)
        self.api_key = settings.NEWS_API_KEY

    def _normalize_team_name(self, team_name: str) -> str:
        value = str(team_name or "").strip()
        value = re.sub(r"\s+", " ", value)
        return value

    def _team_aliases(self, team_name: str) -> list[str]:
        normalized = self._normalize_team_name(team_name)
        lowered = normalized.lower()

        aliases = []
        if normalized:
            aliases.append(normalized)

        simplified = lowered
        simplified = re.sub(r"\bfc\b", "", simplified).strip()
        simplified = re.sub(r"\bcf\b", "", simplified).strip()
        simplified = re.sub(r"\s+", " ", simplified)

        if lowered in self.TEAM_ALIASES:
            aliases.extend(self.TEAM_ALIASES[lowered])
        if simplified in self.TEAM_ALIASES:
            aliases.extend(self.TEAM_ALIASES[simplified])

        if normalized:
            if lowered.endswith(" fc"):
                aliases.append(normalized[:-3].strip())
            else:
                aliases.append(f"{normalized} FC")

        deduped = []
        seen = set()
        for alias in aliases:
            alias = str(alias).strip()
            if not alias:
                continue
            key = alias.lower()
            if key not in seen:
                seen.add(key)
                deduped.append(alias)
        return deduped[:7]

    def _extract_teams(self, match_name: str) -> list[str]:
        raw = str(match_name or "").strip()
        separators = [" vs ", " VS ", " v ", " V ", " - ", " — ", " – "]
        for separator in separators:
            if separator in raw:
                parts = [p.strip() for p in raw.split(separator) if p.strip()]
                if len(parts) >= 2:
                    return parts[:2]
        return [raw] if raw else []

    def _quote_aliases(self, aliases: list[str], limit: int | None = None) -> str:
        items = aliases[:limit] if limit else aliases
        return " OR ".join([f'"{a}"' for a in items if str(a).strip()])

    def _build_match_queries(self, teams: list[str], match_name: str) -> list[tuple[str, str]]:
        """
        ВАЖНО:
        Раньше нормальные запросы по двум командам ошибочно зависели от CHAMPIONAT_NEWS_ENABLED.
        Из-за этого при выключенном Championat уходил один слишком узкий exact-match запрос
        и почти всегда возвращался пустой контекст. Теперь NewsAPI-запросы всегда строятся
        по командам, а Championat живёт отдельно как дополнительный источник.
        """
        queries = []

        if len(teams) >= 2:
            team1_aliases = self._team_aliases(teams[0])
            team2_aliases = self._team_aliases(teams[1])

            team1_short = self._quote_aliases(team1_aliases, limit=3)
            team2_short = self._quote_aliases(team2_aliases, limit=3)
            team1_full = self._quote_aliases(team1_aliases)
            team2_full = self._quote_aliases(team2_aliases)

            primary_match_query = (
                f"(({team1_short}) AND ({team2_short}) AND "
                f"(football OR soccer OR preview OR injury OR injuries OR suspension OR lineup OR squad))"
            )
            queries.append(("match", primary_match_query))

            queries.append(("match_name", f'"{match_name}" AND (football OR soccer OR preview OR injury OR lineup)'))

            team1_query = (
                f"({team1_full}) AND "
                f"(football OR soccer OR injury OR injuries OR suspension OR suspended OR lineup OR squad OR doubtful OR unavailable)"
            )
            team2_query = (
                f"({team2_full}) AND "
                f"(football OR soccer OR injury OR injuries OR suspension OR suspended OR lineup OR squad OR doubtful OR unavailable)"
            )

            queries.append(("team_1", team1_query))
            queries.append(("team_2", team2_query))
        else:
            single_query = f'"{match_name}" AND (football OR soccer OR injury OR lineup OR suspension OR preview)'
            queries.append(("single", single_query))

        return queries

    def _build_google_queries(self, teams: list[str], match_name: str) -> list[tuple[str, str]]:
        queries = []

        if len(teams) >= 2:
            team1_aliases = self._team_aliases(teams[0])
            team2_aliases = self._team_aliases(teams[1])

            t1 = team1_aliases[0] if team1_aliases else teams[0]
            t2 = team2_aliases[0] if team2_aliases else teams[1]

            queries.extend(
                [
                    ("google_match_preview", f'"{t1}" "{t2}" football preview injuries suspension lineup'),
                    ("google_match_team_news", f'"{t1}" "{t2}" team news injuries suspensions unavailable doubtful'),
                    ("google_match_injury_list", f'"{t1}" "{t2}" injury list team news unavailable suspended'),
                    ("google_team_1_injuries", f'"{t1}" injury news unavailable doubtful suspended ruled out'),
                    ("google_team_2_injuries", f'"{t2}" injury news unavailable doubtful suspended ruled out'),
                    ("google_team_1_sportsmole", f'site:sportsmole.co.uk/football "{t1}" "injury news"'),
                    ("google_team_2_sportsmole", f'site:sportsmole.co.uk/football "{t2}" "injury news"'),
                    ("google_team_1_premierinjuries", f'site:premierinjuries.com "{t1}" injuries'),
                    ("google_team_2_premierinjuries", f'site:premierinjuries.com "{t2}" injuries'),
                ]
            )

            if match_name:
                queries.append(("google_match_name", f'"{match_name}" football preview injuries lineup'))
        elif match_name:
            queries.append(("google_single", f'"{match_name}" football preview injuries lineup suspension'))

        return queries

    def _request_news(self, query: str, from_date: str) -> list[dict]:
        response = self.session.get(
            "https://newsapi.org/v2/everything",
            params={
                "q": query,
                "apiKey": self.api_key,
                "language": "en",
                "sortBy": "publishedAt",
                "pageSize": 20,
                "from": from_date,
            },
            timeout=10,
        )

        if response.status_code == 429:
            logger.warning("⚠️ NewsAPI вернул 429 (лимит исчерпан). Переключаемся на fallback-источники.")
            NewsAPIClient._quota_exceeded = True
            raise requests.exceptions.HTTPError("429 Too Many Requests", response=response)

        response.raise_for_status()
        return response.json().get("articles", [])

    def _request_google_news_rss(self, query: str) -> list[dict]:
        if os.getenv("GOOGLE_NEWS_ENABLED", self.GOOGLE_NEWS_ENABLED_DEFAULT).strip().lower() not in {"1", "true", "yes", "y", "on"}:
            return []

        # Google News RSS не требует API key. Оператор when: ограничивает шум по старым новостям.
        rss_query = f"{query} when:{self.NEWS_LOOKBACK_DAYS}d"
        url = (
            "https://news.google.com/rss/search?"
            f"q={quote_plus(rss_query)}&hl=en-US&gl=US&ceid=US:en"
        )

        response = self.session.get(
            url,
            timeout=8,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (compatible; QuantBetNewsBot/1.0; "
                    "+https://quantbet.local)"
                )
            },
        )
        response.raise_for_status()

        root = ET.fromstring(response.content)
        articles = []

        for item in root.findall(".//item")[:10]:
            title = self._clean_text(item.findtext("title", ""))
            link = self._clean_text(item.findtext("link", ""))
            description = self._clean_text(self._strip_html(item.findtext("description", "")))
            pub_raw = self._clean_text(item.findtext("pubDate", ""))

            source_el = item.find("source")
            source_name = "Google News"
            if source_el is not None and source_el.text:
                source_name = f"Google News / {self._clean_text(source_el.text)}"

            if not title:
                continue

            published_at = ""
            if pub_raw:
                try:
                    pub_dt = parsedate_to_datetime(pub_raw)
                    if pub_dt.tzinfo is None:
                        pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                    published_at = pub_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                except Exception:
                    published_at = pub_raw

            articles.append(
                {
                    "title": title,
                    "description": description,
                    "content": "",
                    "url": link,
                    "publishedAt": published_at,
                    "source": {"name": source_name},
                    "provider": "google_news_rss",
                }
            )

        return articles

    def _is_valid_article(self, article: dict) -> bool:
        title = str(article.get("title", "")).strip()
        desc = str(article.get("description", "")).strip()
        content = str(article.get("content", "")).strip()

        if not title or title == "[Removed]":
            return False
        if desc.lower() in ["null", "none", "...", ""] and content.lower() in ["null", "none", "...", ""]:
            return False
        return True

    def _clean_text(self, text: str) -> str:
        value = html.unescape(str(text or "")).replace("\n", " ").strip()
        value = re.sub(r"\[\+\d+\s*chars\]", "", value).strip()
        value = re.sub(r"\s{2,}", " ", value).strip()
        return value

    def _strip_html(self, text: str) -> str:
        value = str(text or "")
        value = re.sub(r"<[^>]+>", " ", value)
        value = re.sub(r"\s{2,}", " ", value)
        return value.strip()

    def _dedupe_articles(self, articles: list[dict]) -> list[dict]:
        deduped = []
        seen = set()

        for article in articles:
            title = self._clean_text(article.get("title", "")).lower()
            source = self._clean_text(article.get("source", {}).get("name", "")).lower()
            published = self._clean_text(article.get("publishedAt", ""))
            url = self._clean_text(article.get("url", "")).lower()

            key = (title, source)
            if url:
                key = (title, source, url)
            elif published:
                key = (title, source, published)

            if key in seen:
                continue

            seen.add(key)
            deduped.append(article)

        return deduped

    def _format_championat_news(self, articles: list[dict]) -> list[str]:
        """
        Championat — дополнительный внешний контекст.
        Это не internal verified structured report, поэтому LLM должен использовать его осторожно.
        """
        formatted = []

        for article in articles or []:
            pub_raw = self._clean_text(
                article.get("published_at")
                or article.get("publishedAt")
                or "unknown_date"
            )
            title = self._clean_text(article.get("title", ""))
            desc = self._clean_text(article.get("description", ""))
            url = self._clean_text(article.get("url", ""))

            if not title:
                continue

            line = f"[{pub_raw}] Championat | {title}"

            if desc:
                line += f": {desc[:300].strip()}..."

            if url:
                line += f" | URL: {url}"

            source_url = str(article.get("source_url") or "")
            if source_url == "championat_match_preview_injuries":
                note = (
                    "EXTERNAL MATCH-CENTER INJURY BLOCK from Championat preview. "
                    "Use as external injury context; mention listed names cautiously. "
                    "Do not infer player importance unless stated."
                )
            elif source_url == "championat_match_injuries":
                note = (
                    "EXTERNAL MATCH-CENTER INJURY BLOCK from Championat. "
                    "Use as external injury context."
                )
            else:
                note = str(article.get("note") or "raw supplemental news, not a structured injury/suspension report.")
            line += f" | NOTE: {note}"
            formatted.append(line)

        return formatted


    def _sportsmole_slug(self, team_name: str) -> str:
        normalized = self._normalize_team_name(team_name).lower()
        normalized = re.sub(r"\bfc\b", "", normalized).strip()
        normalized = re.sub(r"\s+", " ", normalized)

        if normalized in self.SPORTSMOLE_TEAM_SLUGS:
            return self.SPORTSMOLE_TEAM_SLUGS[normalized]

        # fallback for non-mapped teams
        value = normalized
        value = value.replace("&", "and")
        value = re.sub(r"[^a-z0-9\s-]", "", value)
        value = re.sub(r"\s+", "-", value).strip("-")
        return value

    def _extract_relevant_injury_sentences(self, cleaned_text: str, team_name: str, limit: int = 14) -> str:
        text_value = self._clean_text(cleaned_text)
        if not text_value:
            return ""

        keywords = [
            "injury", "injuries", "injured", "doubt", "doubtful", "fitness",
            "ruled out", "out of", "unavailable", "absent", "suspended",
            "suspension", "ban", "hamstring", "knee", "ankle", "calf",
            "thigh", "muscle", "groin", "illness", "knock", "set to miss",
            "will miss", "miss out", "return", "recovery",
        ]

        # Split after cleaning. SportsMole pages often become one long text,
        # so also capture windows around injury keywords.
        chunks = re.split(r"(?<=[.!?])\s+|\s{3,}", text_value)
        picked = []
        seen = set()

        for chunk in chunks:
            chunk = self._clean_text(chunk)
            if len(chunk) < 25:
                continue
            low = chunk.lower()
            if any(k in low for k in keywords):
                normalized = chunk[:500]
                key = normalized.lower()
                if key not in seen:
                    seen.add(key)
                    picked.append(normalized)
            if len(picked) >= limit:
                break

        if len(picked) < 3:
            low_text = text_value.lower()
            for kw in keywords:
                start_search = 0
                while True:
                    idx = low_text.find(kw, start_search)
                    if idx < 0:
                        break
                    start = max(0, idx - 260)
                    end = min(len(text_value), idx + 420)
                    window = self._clean_text(text_value[start:end])
                    if len(window) >= 40:
                        key = window.lower()
                        if key not in seen:
                            seen.add(key)
                            picked.append(window)
                    start_search = idx + len(kw)
                    if len(picked) >= limit:
                        break
                if len(picked) >= limit:
                    break

        if not picked:
            return ""

        header = (
            f"EXTERNAL SPORTS MOLE INJURY PAGE for {team_name}. "
            "Use as external current team injury context, not as internal verified lineup. "
            "Mention player names only if visible in this text."
        )
        return header + " " + " | ".join(picked[:limit])

    def _fetch_sportsmole_injury_articles(self, teams: list[str], match_name: str) -> list[dict]:
        """
        Free lightweight injury fallback.

        Sports Mole maintains team-level injury-news pages. This is not perfect structured
        lineup data, but it is much better than letting the LLM infer that there are no injuries.
        Enabled by default; disable with SPORTSMOLE_INJURY_ENABLED=0.
        """
        if os.getenv("SPORTSMOLE_INJURY_ENABLED", "1").strip().lower() not in {"1", "true", "yes", "y", "on"}:
            return []

        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        result = []

        for team in teams[:2]:
            team_clean = self._normalize_team_name(team)
            if not team_clean:
                continue

            slug = self._sportsmole_slug(team_clean)
            if not slug:
                continue

            urls = [
                f"https://www.sportsmole.co.uk/football/{slug}/injury-news.html",
                f"https://www.sportsmole.co.uk/football/{slug}/injury-news/",
            ]

            fetched = False
            for url in urls:
                try:
                    response = self.session.get(
                        url,
                        timeout=8,
                        headers={
                            "User-Agent": (
                                "Mozilla/5.0 (compatible; QuantBetNewsBot/1.0; "
                                "+https://quantbet.local)"
                            )
                        },
                    )

                    if response.status_code == 404:
                        continue

                    response.raise_for_status()

                    html_text = response.text or ""
                    html_text = re.sub(r"(?is)<script.*?</script>", " ", html_text)
                    html_text = re.sub(r"(?is)<style.*?</style>", " ", html_text)
                    html_text = re.sub(r"(?is)<nav.*?</nav>", " ", html_text)
                    html_text = re.sub(r"(?is)<footer.*?</footer>", " ", html_text)

                    cleaned = self._clean_text(self._strip_html(html_text))
                    low = cleaned.lower()

                    if "page not found" in low or "404" in low[:300]:
                        continue

                    summary = self._extract_relevant_injury_sentences(cleaned, team_clean)
                    if not summary:
                        continue

                    result.append(
                        {
                            "title": f"{team_clean} injury news",
                            "description": summary[:1800],
                            "content": "",
                            "url": url,
                            "publishedAt": now_iso,
                            "source": {"name": "Sports Mole injury page"},
                            "provider": "sportsmole_injury_page",
                        }
                    )

                    logger.info(
                        f"🩺 SportsMole injury page success | match={match_name} | "
                        f"team={team_clean} | slug={slug} | url={url} | summary_len={len(summary)}"
                    )

                    fetched = True
                    break

                except requests.exceptions.RequestException as e:
                    logger.warning(
                        f"⚠️ SportsMole injury page request failed | match={match_name} | "
                        f"team={team_clean} | url={url} | error={e}"
                    )
                    continue
                except Exception as e:
                    logger.warning(
                        f"⚠️ SportsMole injury page parse failed | match={match_name} | "
                        f"team={team_clean} | url={url} | error={e}"
                    )
                    continue

            if not fetched:
                logger.info(
                    f"🩺 SportsMole injury page empty | match={match_name} | "
                    f"team={team_clean} | slug={slug}"
                )

        return result

    def _fetch_championat_articles(self, teams: list[str], match_name: str) -> list[dict]:
        """
        Championat оставлен за feature flag.
        Включение: CHAMPIONAT_NEWS_ENABLED=1.
        Если интеграция зависнет/упадёт, основной анализ не ломаем.
        """
        if os.getenv("CHAMPIONAT_NEWS_ENABLED", "0").strip().lower() not in {"1", "true", "yes", "y", "on"}:
            return []

        if len(teams) < 2:
            return []

        try:
            articles = get_championat_match_news(teams[0], teams[1], limit=6)
            logger.info(
                f"📰 Championat supplemental news | match={match_name} | "
                f"teams={teams} | articles={len(articles or [])}"
            )
            return articles or []
        except Exception as e:
            logger.warning(f"⚠️ Championat supplemental news failed | match={match_name} | error={e}")
            return []

    def _parse_published_dt(self, pub_raw: str) -> datetime | None:
        pub_raw = str(pub_raw or "").strip()
        if not pub_raw:
            return None

        parsers = [
            lambda value: datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc),
            lambda value: parsedate_to_datetime(value).astimezone(timezone.utc),
        ]

        for parser in parsers:
            try:
                dt = parser(pub_raw)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc)
            except Exception:
                continue

        return None

    def _build_result_from_articles(
        self,
        match_name: str,
        teams: list[str],
        articles: list[dict],
        championat_articles: list[dict],
        query_debug: list[str],
    ) -> dict:
        now = datetime.now(timezone.utc)

        articles = self._dedupe_articles(articles)[: self.MAX_ARTICLES_TOTAL]
        championat_news_list = self._format_championat_news(championat_articles)

        if not articles and not championat_news_list:
            result = {
                "context": (
                    "Свежие новости из NewsAPI/Google News/Championat не найдены. "
                    "Это означает не отсутствие травм, а отсутствие подтверждённого новостного контекста в подключённых источниках."
                ),
                "source_count": 0,
                "freshness_hours": 999,
                "provider": "empty",
            }
            logger.info(
                f"📰 News empty | match={match_name} | teams={teams} | "
                f"queries={'; '.join(query_debug) if query_debug else 'none'}"
            )
            return result

        news_list = []
        unique_sources = set()
        freshest_dt = None

        for article in articles:
            pub_raw = str(article.get("publishedAt", "")).strip()
            pub_dt = self._parse_published_dt(pub_raw)

            if pub_dt and (freshest_dt is None or pub_dt > freshest_dt):
                freshest_dt = pub_dt

            source_name = self._clean_text(article.get("source", {}).get("name", "Unknown")) or "Unknown"
            unique_sources.add(source_name)

            title = self._clean_text(article.get("title", ""))
            desc_clean = self._clean_text(article.get("description", ""))
            content_clean = self._clean_text(article.get("content", ""))
            url = self._clean_text(article.get("url", ""))

            combined_text = desc_clean
            if content_clean and content_clean.lower() not in combined_text.lower():
                combined_text = f"{combined_text} {content_clean}".strip()

            combined_text = combined_text[:420].strip()

            provider = str(article.get("provider") or "newsapi").strip()
            provider_label = "Google News RSS" if provider == "google_news_rss" else "NewsAPI"

            if combined_text:
                line = f"[{pub_raw or 'unknown_date'}] {source_name} via {provider_label} | {title}: {combined_text}..."
            else:
                line = f"[{pub_raw or 'unknown_date'}] {source_name} via {provider_label} | {title}"

            if url:
                line += f" | URL: {url}"

            news_list.append(line)

        if championat_news_list:
            championat_header = (
                "Контекст Championat ниже может включать обычные новости и внешний блок матч-центра "
                "'Травмированные игроки'. Если присутствует Championat match preview injury block, "
                "используй его как внешний список травмированных игроков с явным указанием источника Championat. "
                "Не называй его внутренним verified structured report и не делай вывод о ключевом статусе игрока, "
                "если это прямо не указано источником."
            )
            news_list = [championat_header] + championat_news_list + news_list
            unique_sources.add("Championat")

        freshness = int((now - freshest_dt).total_seconds() / 3600) if freshest_dt else 999

        result = {
            "context": "\n".join(news_list),
            "source_count": len(unique_sources),
            "freshness_hours": freshness,
            "provider": "newsapi_google_championat",
        }

        logger.info(
            f"📰 News success | match={match_name} | teams={teams} | "
            f"articles={len(articles)} | championat={len(championat_articles or [])} | "
            f"sources={len(unique_sources)} | freshness_hours={freshness} | "
            f"queries={'; '.join(query_debug)}"
        )

        return result

    def fetch_latest_news(self, match_name: str) -> dict:
        now = datetime.now(timezone.utc)
        cache_key = str(match_name or "").strip().lower()

        if cache_key in NewsAPIClient._cache and cache_key in NewsAPIClient._cache_time:
            if (now - NewsAPIClient._cache_time[cache_key]).total_seconds() < self.GOOGLE_NEWS_TTL_SECONDS:
                return NewsAPIClient._cache[cache_key]

        teams = self._extract_teams(match_name)
        from_date = (now - timedelta(days=self.NEWS_LOOKBACK_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")

        collected_articles = []
        query_debug = []

        championat_articles = self._fetch_championat_articles(teams, match_name)

        sportsmole_articles = self._fetch_sportsmole_injury_articles(teams, match_name)
        if sportsmole_articles:
            collected_articles.extend(sportsmole_articles)
            query_debug.append(f"sportsmole_injury:{len(sportsmole_articles)}")

        # 1. NewsAPI, если ключ есть и лимит ещё не прибит 429.
        if self.api_key and not NewsAPIClient._quota_exceeded:
            newsapi_queries = self._build_match_queries(teams, match_name)

            for query_type, query in newsapi_queries:
                if NewsAPIClient._quota_exceeded:
                    break

                try:
                    articles = self._request_news(query, from_date)
                    valid_articles = [a for a in articles if self._is_valid_article(a)]
                    query_debug.append(f"newsapi_{query_type}:{len(valid_articles)}")

                    logger.info(
                        f"📰 NewsAPI query | match={match_name} | type={query_type} | "
                        f"valid_articles={len(valid_articles)} | query={query}"
                    )

                    collected_articles.extend(valid_articles)
                except requests.exceptions.RequestException as e:
                    if "429" in str(e) or "too many requests" in str(e).lower():
                        logger.warning(
                            f"⚠️ NewsAPI 429 | match={match_name} | type={query_type} | fallback=google_news"
                        )
                        NewsAPIClient._quota_exceeded = True
                        break

                    logger.error(
                        f"❌ Ошибка NewsAPI запроса | match={match_name} | type={query_type} | error={e}"
                    )
                    continue
        else:
            reason = "no_key" if not self.api_key else "quota_exceeded"
            query_debug.append(f"newsapi_skipped:{reason}")
            logger.info(f"📰 NewsAPI skipped | match={match_name} | reason={reason}")

        # 2. Google News RSS — бесплатный fallback без API key.
        # Запускаем всегда, если NewsAPI пустой/лимитный, и также добавляем немного контекста,
        # если NewsAPI дал мало источников.
        should_use_google = (
            os.getenv("GOOGLE_NEWS_ENABLED", self.GOOGLE_NEWS_ENABLED_DEFAULT).strip().lower()
            in {"1", "true", "yes", "y", "on"}
        )

        if should_use_google and len(collected_articles) < 8:
            google_queries = self._build_google_queries(teams, match_name)

            for query_type, query in google_queries:
                try:
                    articles = self._request_google_news_rss(query)
                    valid_articles = [a for a in articles if self._is_valid_article(a)]
                    query_debug.append(f"{query_type}:{len(valid_articles)}")

                    logger.info(
                        f"📰 Google News RSS query | match={match_name} | type={query_type} | "
                        f"valid_articles={len(valid_articles)} | query={query}"
                    )

                    collected_articles.extend(valid_articles)

                    # Не долбим Google лишним: если уже набрали достаточно, хватит.
                    if len(collected_articles) >= self.MAX_ARTICLES_TOTAL:
                        break
                except requests.exceptions.RequestException as e:
                    logger.warning(
                        f"⚠️ Google News RSS request failed | match={match_name} | type={query_type} | error={e}"
                    )
                    continue
                except Exception as e:
                    logger.warning(
                        f"⚠️ Google News RSS parse failed | match={match_name} | type={query_type} | error={e}"
                    )
                    continue

        result = self._build_result_from_articles(
            match_name=match_name,
            teams=teams,
            articles=collected_articles,
            championat_articles=championat_articles,
            query_debug=query_debug,
        )

        NewsAPIClient._cache[cache_key] = result
        NewsAPIClient._cache_time[cache_key] = now

        return result


class OpenRouterClient:
    def __init__(self):
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=settings.OPENROUTER_API_KEY,
        )

    def generate_risk_analysis(self, prompt: str, model: str = "openai/gpt-4o-mini") -> str:
        response = self.client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Ты футбольный эксперт-аналитик уровня ТВ-студии и профессиональный betting analyst. "
                        "Пиши по-русски, конкретно и без шаблонов. Различай ключевых игроков, ротацию, "
                        "молодёжный контур и резервных вратарей. Не выдумывай факты. Если данных недостаточно — "
                        "прямо скажи это, но не повторяй один и тот же шаблонный абзац для разных матчей. "
                        "Если edge слабый или рынок почти равен модели, не продавай ставку как сильный value. "
                        "Не используй память о старых составах команд: не называй игроков, если их нет во входных данных. "
                        "Если список травм/отсутствующих не передан, не утверждай, что потерь нет. "
                        "Для value используй только переданный model/market context и формулу EV = probability * odd - 1; "
                        "ev=0.10 означает +10%, ev=0.3965 означает +39.65%, поэтому не называй EV >= 0.10 слабым. "
                        "Не путай Bayern Munich/FC Bayern München с Bayer Leverkusen. "
                        "Возвращай только валидный JSON без markdown, комментариев и лишнего текста."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.18,
            timeout=25,
        )
        return response.choices[0].message.content.strip()
