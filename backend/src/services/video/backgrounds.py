"""
services/video/backgrounds.py — Добыча фонов для сцен (Фаза 5 + визуал-апгрейд).

ЗАДАЧА: на каждую сцену дать ФАЙЛ-ФОН (видео/фото) для ffmpeg-сборки (Фаза 6).
Масштаб/кроп/Ken Burns — в Фазе 6. Здесь качаем сырьё; сцена НИКОГДА без фона.

═══════════════════════════════════════════════════════════════════════════
ВИЗУАЛ-АПГРЕЙД (профессиональное качество под спорт-нишу):
  Вместо «football match» (generic) строим ТОЧНЫЙ запрос из данных матча:
  роль сцены + реальные команды/лига → "Marseille football Velodrome" и т.п.

  Блоки:
    1) parse_teams / canon_team / _club  — нормализация названий из match_ctx
    2) build_bg_query(role, kw, ctx)     — запрос по роли+командам (каскад слов)
    3) _score/_pick                      — мягкий фильтр мусора (Pixabay-теги +
                                           Pexels-alt; где данных нет — НЕ штрафуем)
    4) resolve_background                 — каскад: команда→лига→LLM-ключи→generic,
                                           ×2 медиа ×2 источника, всегда результат
═══════════════════════════════════════════════════════════════════════════

Приоритет источников (фолбэки вниз, сцена НИКОГДА без фона):
  1) Pexels VIDEO   — анимированный футаж (лучший вариант)
  2) Pexels PHOTO   — Ken Burns оживит в Ф6
  3) Pixabay PHOTO  — резерв + реальные игроки/стадионы (Месси/Бернабеу)
  4) Генеративный ffmpeg-градиент по палитре стиля — гарантированный фон

СОВМЕСТИМОСТЬ: fetch_background_for_scene / fetch_backgrounds_for_scenes сохранены
(их зовёт backgrounds_job_service). Умный запрос включается, если в сцене есть
match_ctx/role; иначе — прежнее поведение через bg_keywords (плавная деградация).

Кэш: общий uploads/videos/_bg_cache/, имя = md5(kind|query|orientation).<ext>.
Сеть: httpx с таймаутами. ffmpeg-фолбэк — nice + threads (щадим соседей).
Ни БД, ни нашего API здесь нет.
"""
from __future__ import annotations

import hashlib
import logging
import os
import random
import subprocess
from dataclasses import dataclass, asdict, field
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

# --- Конфиг из окружения (консистентно с tts/subtitles job-сервисами) ---
VIDEO_OUTPUT_DIR = os.environ.get("VIDEO_OUTPUT_DIR", "uploads/videos")
PEXELS_API_KEY = os.environ.get("PEXELS_API_KEY", "")
PIXABAY_API_KEY = os.environ.get("PIXABAY_API_KEY", "")

# Общий кэш фонов (вне папок job — переиспользуется между роликами).
BG_CACHE_DIR = os.path.join(VIDEO_OUTPUT_DIR, "_bg_cache")

# Сеть
_HTTP_TIMEOUT = 15.0          # на запрос к API (search)
_DOWNLOAD_TIMEOUT = 60.0      # на скачивание файла (видео тяжелее фото)
_PER_PAGE = 20                # кандидатов на сцену (для фильтра качества)
# Было 5. При жёстком фильтре качества (чужой спорт, городской мусор)
# из пяти кандидатов часто проходил один, и он же оседал в кэше под
# ключом запроса — отсюда 24 повтора одного футажа по всей базе.
# 20 даёт фильтру запас и делает случайный выбор осмысленным.
_SEARCH_PAGES = 3             # с какой страницы выдачи брать (1.._SEARCH_PAGES)

# Целевая геометрия ролика (для выбора ориентации/масштаба ген-фона).
TARGET_W = 1080
TARGET_H = 1920

# ffmpeg-фолбэк: щадящие лимиты для соседей.
_FFMPEG_NICE = ["nice", "-n", "10"]
_FFMPEG_THREADS = ["-threads", "2"]
_GEN_FALLBACK_SECONDS_DEFAULT = 6.0  # если у сцены нет длительности


class BackgroundError(RuntimeError):
    """Ошибка добычи фона (не должна ронять пайплайн выше без нужды)."""


@dataclass
class SceneBackground:
    """Фон одной сцены."""
    index: int
    kind: str                 # pexels_video | pexels_photo | pixabay_photo | generated
    path: str                 # путь к файлу-фону
    query: str                # использованный поисковый запрос (или '' для generated)
    source_url: Optional[str] # прямая ссылка на источник (None для generated)
    cached: bool              # True если взят из кэша (не качали заново)
    # Строка атрибуции для описания поста. Обязательна для фото Wikimedia
    # Commons под CC BY / CC BY-SA: лицензия требует указать автора и
    # лицензию. Пустая для стока (Pexels/Pixabay её не требуют) и для
    # генеративного фона. Поле с дефолтом -> прежние позиционные вызовы
    # SceneBackground(...) продолжают работать без правок.
    attribution: Optional[str] = None

    def as_dict(self) -> dict:
        return asdict(self)


# =====================================================================
# БЛОК 1 · Нормализация данных матча (команды/лига из match_ctx)
# =====================================================================
def parse_teams(match_name: str) -> tuple[str, str]:
    """'A vs B' -> (home, away). Разделители: vs / VS / - / – ."""
    if not match_name:
        return "", ""
    for sep in (" vs ", " VS ", " Vs ", " - ", " – ", " — "):
        if sep in match_name:
            a, b = match_name.split(sep, 1)
            return a.strip(), b.strip()
    return match_name.strip(), ""


# «Шум» официальных названий — режем для стокового запроса.
_TEAM_NOISE = [
    "Olympique de ", "Olympique ", "Club Atlético de ", "Atlético de ",
    "Athletic ", "Real ", "RC ", "AC ", "CF ", "FC ", "SC ", "AS ",
    "Association ", "Sporting ", "Football ", "Club ", " Alsace", " CF", " FC",
    " Calcio", " 1907", " 1913",
]

# Каноничные короткие имена для стока (расширяемо).
_TEAM_CANON = {
    "olympique de marseille": "Marseille",
    "rc strasbourg alsace": "Strasbourg",
    "athletic club": "Athletic Bilbao",
    "sevilla fc": "Sevilla",
    "club atlético de madrid": "Atletico Madrid",
    "villarreal cf": "Villarreal",
    "torino fc": "Torino",
    "ac milan": "AC Milan",
    "manchester city": "Manchester City",
    "manchester united": "Manchester United",
    "liverpool": "Liverpool",
    "arsenal": "Arsenal",
    "chelsea": "Chelsea",
    "real madrid": "Real Madrid",
    "fc barcelona": "Barcelona",
    "bayern münchen": "Bayern Munich",
    "borussia dortmund": "Borussia Dortmund",
    "paris saint-germain": "Paris Saint-Germain",
    "juventus": "Juventus",
    "inter": "Inter Milan",
    "napoli": "Napoli",
}


def canon_team(name: str) -> str:
    """Каноничное короткое имя команды для стокового запроса."""
    if not name:
        return ""
    key = name.lower().strip()
    if key in _TEAM_CANON:
        return _TEAM_CANON[key]
    n = name
    for w in _TEAM_NOISE:
        n = n.replace(w, "")
    n = n.strip()
    return n or name


# Клуб ≠ город: уточняем стадион/принадлежность (иначе Pexels даёт город Liverpool).
_CLUB_FIX = {
    "liverpool": "Liverpool FC Anfield stadium",
    "manchester city": "Manchester City Etihad stadium",
    "manchester united": "Manchester United Old Trafford",
    "arsenal": "Arsenal Emirates stadium",
    "chelsea": "Chelsea Stamford Bridge",
    "marseille": "Marseille Velodrome stadium",
    "strasbourg": "Strasbourg football stadium",
    "real madrid": "Real Madrid Bernabeu stadium",
    "barcelona": "Barcelona Camp Nou stadium",
    "atletico madrid": "Atletico Madrid football",
    "sevilla": "Sevilla football stadium",
    "athletic bilbao": "Athletic Bilbao San Mames",
    "villarreal": "Villarreal football stadium",
    "torino": "Torino football stadium",
    "ac milan": "AC Milan San Siro stadium",
    "inter milan": "Inter Milan San Siro",
    "juventus": "Juventus Allianz stadium",
    "napoli": "Napoli football stadium",
    "bayern munich": "Bayern Munich Allianz Arena",
    "borussia dortmund": "Borussia Dortmund Signal Iduna",
    "paris saint-germain": "PSG Parc des Princes",
}


def _club(name: str) -> Optional[str]:
    """Запрос по клубу с уточнением стадиона (клуб≠город)."""
    if not name:
        return None
    return _CLUB_FIX.get(name.lower().strip(), f"{name} football club")


# =====================================================================
# БЛОК 1.5 · ФОТО ПЕРСОНЫ (приоритет №0 над всем стоком)
# =====================================================================
# «Картинка = тема» в самом сильном виде: когда ролик про Кройфа, в кадре
# должен быть ОН, а не абстрактный стоковый футболист. Сток такого дать не
# может — у Pexels/Pixabay нет прав на изображения действующих игроков.
# Источник: Wikidata P18 -> Wikimedia Commons, свободные лицензии.
# Подробности и юридическая часть — в шапке entity_images.py.

# Роли, которым фото человека идёт на пользу, в порядке ПРИОРИТЕТА.
# Порядок важен: в ролике-цитате лицо автора нужно на quote_body (там
# звучит сама фраза), а не на hook — иначе главный кадр достанется
# проходной сцене. В остальных форматах логика та же: фото туда, где
# человек упомянут по существу.
_ENTITY_ROLE_PRIORITY = (
    "quote_body", "point_1", "news_fact", "result", "our_angle",
    "hook", "point_2", "prediction", "takeaway",
)


def pick_entity_scene(scenes: list) -> int:
    """
    Индекс сцены, которой отдать фото персоны. -1 если подходящей нет.

    Одно фото на ролик — намеренно: то же лицо во всех сценах подряд
    выглядит как заставка, а не как монтаж. Остальные сцены берут сток
    и дают смену картинки.
    """
    if not isinstance(scenes, list):
        return -1
    by_role: dict = {}
    for i, sc in enumerate(scenes):
        if isinstance(sc, dict) and sc.get("role") not in by_role:
            by_role[sc.get("role")] = i
    for role in _ENTITY_ROLE_PRIORITY:
        if role in by_role:
            return by_role[role]
    return 0 if scenes else -1


# Роли, где реальная арена уместна: матч/результат/хук.
# Редакционные сцены (takeaway/metrics/cta) оставляем стоку — там нужна атмосфера.
_VENUE_ROLES = frozenset({
    "hook", "pick_1", "pick_2", "pick_3", "best_pick", "prediction", "result",
})


def _venue_background(ctx: Optional[dict], role: str,
                      index: int, used: set) -> Optional["SceneBackground"]:
    """
    Фото домашней арены из Wikimedia Commons. None при любой неудаче ->
    каскад стока продолжается без изменений.

    Вызываем только для матчевых сцен: ctx содержит home_q/away_q, роль
    входит в _VENUE_ROLES.
    """
    if not ctx or role not in _VENUE_ROLES:
        return None
    home = ctx.get("home_q") or ""
    away = ctx.get("away_q") or ""
    if not home and not away:
        return None
    try:
        from src.services.video import entity_images
    except Exception as e:  # noqa: BLE001
        logger.warning("backgrounds: entity_images недоступен (venue): %s", e)
        return None
    img = None
    for club in filter(None, [home, away]):
        try:
            img = entity_images.get_venue_image(str(club))
        except Exception as e:  # noqa: BLE001
            logger.warning("backgrounds: venue %r упало: %s", club, e)
            continue
        if img is not None:
            break
    if img is None:
        return None
    if os.path.abspath(img.path) in used:
        return None
    logger.info("backgrounds: сцена %s -> арена %s (%dx%d, %s)",
                index, img.name, img.width, img.height, img.license)
    return SceneBackground(
        index=index,
        kind="commons_photo",
        path=img.path,
        query=f"venue:{img.name}",
        source_url=img.source_url,
        cached=True,
        attribution=entity_images.attribution_line(img),
    )


def _entity_background(entity_hint: str, index: int,
                       used: set) -> Optional["SceneBackground"]:
    """
    Фото персоны как фон сцены. None при любой неудаче (нет персоны, нет
    фото, лицензия не подходит, сеть) -> каскад стока идёт как обычно.

    Импорт локальный: entity_images ходит в сеть и в Redis, а backgrounds
    импортируется в том числе там, где фото не нужно.
    """
    if not entity_hint:
        return None
    try:
        from src.services.video import entity_images
    except Exception as e:  # noqa: BLE001
        logger.warning("backgrounds: entity_images недоступен: %s", e)
        return None
    try:
        img = entity_images.get_person_image(str(entity_hint))
    except Exception as e:  # noqa: BLE001 — фото не должно ронять рендер
        logger.warning("backgrounds: фото персоны %r упало: %s", entity_hint, e)
        return None
    if img is None:
        return None
    if os.path.abspath(img.path) in used:
        return None
    logger.info("backgrounds: сцена %s -> фото персоны %s (%dx%d, %s)",
                index, img.name, img.width, img.height, img.license)
    return SceneBackground(
        index=index,
        # Отдельный kind: compose обязан обрабатывать это как ФОТО
        # (zoompan/Ken Burns), а не как видео. См. _PHOTO_KINDS в compose.py.
        kind="commons_photo",
        path=img.path,
        query=f"person:{img.name}",
        source_url=img.source_url,
        cached=True,                       # entity_images кэширует сам
        attribution=entity_images.attribution_line(img),
    )


# =====================================================================
# БЛОК 2 · Умный построитель запроса (роль + команды + каскад)
# =====================================================================
# generic-хвост по роли (последний шанс перед абсолютным фолбэком).
_ROLE_GENERIC = {
    "hook": "football stadium crowd",
    "pick_1": "football match action",
    "pick_2": "football match action",
    "pick_3": "football match action",
    "best_pick": "football goal celebration",
    "prediction": "football match action",
    "result": "football goal celebration",
    "summary_metrics": "football scoreboard stadium",
    "takeaway": "football stadium lights night",
    "outro_cta": "football stadium lights night",
    "point_1": "football tactics pitch",
    "point_2": "football tactics pitch",
    "quote_body": "football stadium atmosphere",
}
_ABSOLUTE_GENERIC = "football soccer stadium"


def _keyword_is_safe(text: str) -> bool:
    """
    LLM-ключ допускается в каскад ТОЛЬКО если он про футбол и не про чужой
    спорт/городской мусор. Анти-химера: 'analytical thinking'/'smart investor'/
    'chess board' -> отбрасываются, каскад падает на футбольный role-generic.
    """
    toks = {t.strip() for t in str(text).lower().replace(",", " ").split() if t.strip()}
    if not toks:
        return False
    if toks & _WRONG_SPORT or toks & _CITY_JUNK:
        return False
    if "american" in toks and "football" in toks:
        return False
    return bool(toks & _SOCCER)


# В англоязычных стоках (Pexels/Pixabay) «football» по умолчанию означает
# АМЕРИКАНСКИЙ футбол: шлемы, овальный мяч, регби-подобная свалка. Именно
# так в ролик про Пеле попал кадр с американским футболом (job 27, запрос
# «football training sunrise»). Международный термин для нашего вида
# спорта — «soccer», и стоки размечены именно им.
#
# Заменяем на выходе, а не в банках: одна точка вместо 127 правок, и
# покрывает разом bg_hint, ключи LLM и role-generic запросы. В русских
# текстах банка слово «football» остаётся — оно там читается верно.
def _to_soccer(q: str) -> str:
    """football -> soccer (если soccer ещё не упомянут)."""
    low = q.lower()
    if "soccer" in low:
        return q
    out, changed = [], False
    for w in q.split():
        if w.lower().strip(",.") == "football":
            out.append("soccer"); changed = True
        else:
            out.append(w)
    return " ".join(out) if changed else q


def build_bg_query(role: str, bg_keywords, ctx: Optional[dict],
                   bg_hint=None) -> list[str]:
    """
    Каскад поисковых запросов для сцены: от самого точного (команда+стадион)
    к общему (generic-футбол). Возвращает УПОРЯДОЧЕННЫЙ список (пробуем сверху).

    role        — роль сцены (hook/pick_1.../outro_cta/...).
    bg_keywords — LLM-ключи сцены (усиление, идут в середину каскада).
    ctx         — match_ctx сцены (home_q/away_q/league) или None (образование).
    """
    role = role or ""
    ctx = ctx or {}
    home = ctx.get("home_q") or ""
    away = ctx.get("away_q") or ""
    league = ctx.get("league") or ""

    q: list[str] = []

    # 0) bg_hint из БАНКА ТЕМ — самый точный запрос, идёт первым.
    # LLM-ключи (bg_keywords) на практике дают мусор: живой прогон
    # 28.08.2026 вернул «poker face», «money rain», «fashion runway»,
    # «tactical scheme» — _keyword_is_safe отбрасывает их как не-футбол,
    # и сцена падает в role-generic. bg_hint написан вручную под каждую
    # тему банка и проверен, поэтому идёт без фильтра.
    if bg_hint:
        hints = bg_hint if isinstance(bg_hint, (list, tuple)) else [bg_hint]
        for h in hints:
            t = str(h).strip()
            if t and t not in q:
                q.append(t)

    # 1) точные запросы по роли + командам
    if role == "hook" and home:
        c = _club(home)
        if c:
            q.append(c)
        q.append(home)
        if league:
            q.append(f"{league} stadium")
    elif role in ("pick_1", "pick_2", "pick_3", "best_pick", "prediction"):
        ch, ca = _club(home), _club(away)
        if ch:
            q.append(ch)
        if ca:
            q.append(ca)
        if league:
            q.append(f"{league} football match")
    elif role == "result":
        if league:
            q.append(f"{league} football celebration")
        q.append("football goal celebration")
    elif role in ("summary_metrics",):
        q.append("football statistics data screen")
        q.append("football scoreboard stadium")
    elif role in ("outro_cta", "takeaway", "quote_body", "point_1", "point_2"):
        q.append("football stadium night")
        q.append("football silhouette dramatic")

    # 2) LLM-ключи — ТОЛЬКО футбол-безопасные (анти-химера: дропаем абстракт/чужой спорт)
    _kws = (bg_keywords if isinstance(bg_keywords, list)
            else [bg_keywords] if isinstance(bg_keywords, str) else [])
    for k in _kws:
        s = str(k).strip()
        if s and _keyword_is_safe(s):
            q.append(s)

    # 3) generic-хвост по роли + абсолютный фолбэк
    q.append(_ROLE_GENERIC.get(role, "football stadium"))
    q.append(_ABSOLUTE_GENERIC)

    # дедуп с сохранением порядка
    seen: set = set()
    out: list[str] = []
    for x in q:
        xl = x.lower().strip()
        if x and xl not in seen:
            seen.add(xl)
            out.append(x)
    return out


# =====================================================================
# БЛОК 3 · Фильтр качества выдачи (мягкий: где нет тегов — не штрафуем)
# =====================================================================
_SOCCER = {
    "football", "soccer", "stadium", "pitch", "goalkeeper", "goal",
    "footballer", "midfielder", "striker", "kickoff", "penalty",
    "fans", "supporters", "terraces", "grandstand", "matchday",
}
# Чужие виды спорта — реально встречались в дампе (Pixabay): бокс, ам.футбол.
_WRONG_SPORT = {
    "boxing", "box", "boxer", "fighter", "ring", "mma", "wrestling",
    "rugby", "basketball", "tennis", "cricket", "baseball", "hockey",
    "golf", "cycling", "swimming", "volleyball", "handball", "athletics",
    "touchdown", "quarterback", "nfl", "gridiron",
}
# «Ам. футбол» — двусловное; ловим по подстроке отдельно (american + football).
_CITY_JUNK = {
    "church", "cathedral", "facade", "spire", "religious", "temple",
    "skyscraper", "pond", "park", "architecture", "building", "buildings",
    "tower", "street", "city", "urban", "downtown", "shopping", "mall",
    "flower", "nature", "landscape", "food", "wedding", "fashion",
    "glass", "glasses", "drink", "drinks", "champagne", "wine",
    "alcohol", "cocktail", "crystal", "bar", "liquor", "bottle",
    "cup", "whiskey", "beer", "beverage",
}


def _tokens_from_hit(hit: dict) -> set:
    """
    Собирает токены-описатели из hit. Pixabay даёт 'tags' (строка через запятую).
    Pexels фото даёт 'alt' (описание). Видео Pexels описания не имеет → пусто.
    """
    text = ""
    if hit.get("tags"):
        text = str(hit["tags"])
    elif hit.get("alt"):
        text = str(hit["alt"])
    if not text:
        return set()
    raw = text.lower().replace(",", " ").split()
    return {t.strip() for t in raw if t.strip()}


def _score(hit: dict, wants: list[str]) -> float:
    """
    Жёсткий футбол-скоринг (по фактам дампа 20260821).
    Работает по tags (Pixabay) ИЛИ alt (Pexels фото). Видео Pexels без описания
    -> 0 (нейтрально, НЕ штраф). Логика:
      + за футбольные маркеры и совпадение с wants
      -- за чужой спорт (бокс/регби/ам.футбол) и городской/архитектурный мусор
    """
    tokens = _tokens_from_hit(hit)
    if not tokens:
        return 0.0  # нет описателей (видео Pexels) -> пусть каскад решает

    text = " ".join(tokens)
    s = 0.0
    # футбол
    soccer_hits = len(tokens & _SOCCER)
    s += soccer_hits * 3.0
    if tokens and soccer_hits == 0:
        s -= 5.0  # теги есть, но футбола нет
    s += sum(2.0 for w in wants if any(w in t for t in tokens))
    # чужой спорт — жёсткий минус
    s -= len(tokens & _WRONG_SPORT) * 6.0
    # "american football" двусловное -> ловим по подстроке
    if "american" in tokens and "football" in tokens:
        s -= 8.0
    # городской/архитектурный/природный мусор
    s -= len(tokens & _CITY_JUNK) * 4.0
    return s


def _pick(hits: list, wants: list[str], variant: int = 0) -> Optional[dict]:
    """
    Лучший кандидат. Правила (жёсткие, по приёмке):
      - есть описатели и скор > 0  -> берём (явный футбол);
      - есть описатели и скор <= 0 -> отклоняем (мусор/чужой спорт) -> None;
      - нет описателей (видео Pexels) -> берём первый (фильтровать нечем,
        видео Pexels по футбол-запросу обычно релевантно).
    """
    if not hits:
        return None
    ranked = sorted(hits, key=lambda h: -_score(h, wants))
    # Оставляем всех, кто прошёл фильтр качества, а не только первого:
    # variant выбирает среди них другого кандидата -> разные ролики
    # по одному запросу получают разную картинку.
    ok = [h for h in ranked
          if (not _tokens_from_hit(h)) or _score(h, wants) > 0]
    if not ok:
        return None
    # variant задаёт ОКНО, внутри окна выбираем случайно. Раньше был строгий
    # ok[variant % len(ok)]: при variant=0 (обычный случай) это всегда топовый
    # кандидат -> все ролики по одному запросу получали один кадр, и он же
    # оседал в кэше. Окно из 5 лучших сохраняет релевантность, но даёт
    # реальный разброс между роликами.
    window = ok[: max(1, min(5, len(ok)))] if variant == 0 else ok[variant % len(ok):]
    return random.choice(window or ok)


# Что пробовать первым по роли (реальные игроки/стадионы точнее в ФОТО).
_MEDIA_ORDER = {
    "hook": ["photo", "video"],
    "pick_1": ["photo", "video"],
    "pick_2": ["photo", "video"],
    "pick_3": ["photo", "video"],
    "prediction": ["photo", "video"],
    "best_pick": ["video", "photo"],
    "result": ["video", "photo"],
    "summary_metrics": ["video", "photo"],
    "outro_cta": ["video", "photo"],
    "takeaway": ["video", "photo"],
    "point_1": ["photo", "video"],
    "point_2": ["photo", "video"],
    "quote_body": ["photo", "video"],
}


# =====================================================================
# Вспомогательное (кэш, скачивание, файлы)
# =====================================================================
def _ensure_dir(path: str) -> None:
    os.makedirs(os.path.abspath(path), exist_ok=True)


def _cache_key(kind: str, query: str, orientation: str, ext: str,
               variant: int = 0) -> str:
    """
    Ключ кэша. variant — НОМЕР кандидата в выдаче: без него один запрос навсегда
    залипал на одном файле, и «football stadium night» давал ОДИН И ТОТ ЖЕ ролик
    во всех видео подряд. variant=0 намеренно даёт прежний ключ — накопленный
    кэш (33 файла) не обесценивается.
    """
    raw = f"{kind}|{query.strip().lower()}|{orientation}"
    if variant:
        raw += f"|v{variant}"
    h = hashlib.md5(raw.encode("utf-8")).hexdigest()  # noqa: S324 — не крипто
    return f"{h}.{ext.lstrip('.')}"


def _cached_path(kind: str, query: str, orientation: str, ext: str,
                 variant: int = 0) -> str:
    return os.path.join(BG_CACHE_DIR, _cache_key(kind, query, orientation, ext, variant))


def _valid_file(path: str, min_bytes: int = 1024) -> bool:
    return os.path.exists(path) and os.path.getsize(path) >= min_bytes


def _first_keyword(bg_keywords) -> str:
    """Фолбэк-запрос из bg_keywords (для старых сцен без match_ctx)."""
    if isinstance(bg_keywords, list) and bg_keywords:
        parts = [str(k).strip() for k in bg_keywords if str(k).strip()]
        if parts:
            return " ".join(parts[:3])
    if isinstance(bg_keywords, str) and bg_keywords.strip():
        return bg_keywords.strip()
    return "football soccer stadium"


def _download(url: str, dest: str, headers: Optional[dict] = None) -> None:
    """Потоковое скачивание во временный .part, затем атомарный rename."""
    _ensure_dir(os.path.dirname(os.path.abspath(dest)))
    tmp = dest + ".part"
    try:
        with httpx.stream("GET", url, headers=headers or {}, timeout=_DOWNLOAD_TIMEOUT,
                          follow_redirects=True) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for chunk in r.iter_bytes(chunk_size=65536):
                    if chunk:
                        f.write(chunk)
        if not _valid_file(tmp):
            raise BackgroundError(f"скачанный файл пуст/битый: {url}")
        os.replace(tmp, dest)
    except Exception as e:  # noqa: BLE001
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise BackgroundError(f"download failed {url}: {e}") from e


# =====================================================================
# Источники: Pexels/Pixabay — возвращают СПИСКИ кандидатов (для фильтра)
# =====================================================================
def _rand_page() -> int:
    """
    Случайная страница выдачи стока. Первая страница по одному и тому же
    запросу всегда одна и та же -> все ролики тянули один кадр. Разброс по
    первым _SEARCH_PAGES страницам расширяет пул в разы без новых ключей;
    дальше первых страниц релевантность у стоков заметно падает.
    """
    return random.randint(1, _SEARCH_PAGES)


def _search_pexels(query: str, media: str) -> list[dict]:
    """
    Pexels video|photo -> список кандидатов [{'url','id','w','h','alt'}].
    Не бросает при HTTP-ошибке (каскад разрулит). Тегов Pexels не даёт;
    у фото есть 'alt' (описание) — используем для мягкого фильтра.
    """
    if not PEXELS_API_KEY:
        return []
    try:
        if media == "video":
            r = httpx.get(
                "https://api.pexels.com/videos/search",
                params={"query": query, "per_page": _PER_PAGE,
                        "orientation": "portrait", "page": _rand_page()},
                headers={"Authorization": PEXELS_API_KEY},
                timeout=_HTTP_TIMEOUT,
            )
            r.raise_for_status()
            out: list[dict] = []
            for v in (r.json().get("videos", []) or []):
                # выбираем лучший video_file (portrait, ширина ~1080)
                best_link, best_score = None, -1e9
                for vf in (v.get("video_files") or []):
                    link, w, h = vf.get("link"), vf.get("width") or 0, vf.get("height") or 0
                    if not link or not w or not h:
                        continue
                    score = (2.0 if h >= w else 0.0) - abs(w - TARGET_W) / 1000.0
                    if score > best_score:
                        best_score, best_link = score, link
                        best_w, best_h = w, h
                if best_link:
                    out.append({"url": best_link, "id": v.get("id"),
                                "w": best_w, "h": best_h, "alt": ""})
            return out
        else:  # photo
            r = httpx.get(
                "https://api.pexels.com/v1/search",
                params={"query": query, "per_page": _PER_PAGE,
                        "orientation": "portrait", "page": _rand_page()},
                headers={"Authorization": PEXELS_API_KEY},
                timeout=_HTTP_TIMEOUT,
            )
            r.raise_for_status()
            out = []
            for p in (r.json().get("photos", []) or []):
                src = p.get("src") or {}
                url = src.get("portrait") or src.get("large2x") or src.get("original")
                if url:
                    out.append({"url": url, "id": p.get("id"),
                                "w": p.get("width") or 0, "h": p.get("height") or 0,
                                "alt": p.get("alt") or ""})
            return out
    except Exception as e:  # noqa: BLE001
        logger.warning("pexels %s search failed q=%r: %s", media, query, e)
        return []


def _search_pixabay(query: str, media: str) -> list[dict]:
    """
    Pixabay photo -> список кандидатов [{'url','id','tags','w','h'}].
    Видео Pixabay пока не используем (photo — реальные игроки/стадионы, наш козырь).
    Есть 'tags' -> полноценный фильтр качества.
    """
    if not PIXABAY_API_KEY or media != "photo":
        return []
    try:
        r = httpx.get(
            "https://pixabay.com/api/",
            params={
                "key": PIXABAY_API_KEY, "q": query, "image_type": "photo",
                "orientation": "vertical", "per_page": _PER_PAGE, "safesearch": "true",
            },
            timeout=_HTTP_TIMEOUT,
        )
        r.raise_for_status()
        out: list[dict] = []
        for h in (r.json().get("hits", []) or []):
            url = h.get("largeImageURL") or h.get("webformatURL")
            if url:
                out.append({"url": url, "id": h.get("id"), "tags": h.get("tags") or "",
                            "w": h.get("imageWidth") or 0, "h": h.get("imageHeight") or 0})
        return out
    except Exception as e:  # noqa: BLE001
        logger.warning("pixabay %s search failed q=%r: %s", media, query, e)
        return []


def _kind_for(source_fn, media: str) -> tuple[str, str]:
    """(kind, ext) по источнику+медиа для имени кэша/манифеста."""
    if media == "video":
        return "pexels_video", "mp4"
    if source_fn is _search_pexels:
        return "pexels_photo", "jpg"
    return "pixabay_photo", "jpg"


# =====================================================================
# Источник 4: Генеративный ffmpeg-градиент (гарантированный фон)
# =====================================================================
def _hex_to_ffmpeg_color(hex_color: str) -> str:
    h = (hex_color or "#101018").lstrip("#")
    if len(h) != 6:
        h = "101018"
    return f"0x{h.upper()}"


def _generate_gradient_bg(out_path: str, duration_sec: float, palette: dict,
                          seed: int = 0) -> None:
    """Гарантированный анимированный фон без сети: «дышащий» градиент палитры."""
    _ensure_dir(os.path.dirname(os.path.abspath(out_path)))
    dur = max(1.0, float(duration_sec or _GEN_FALLBACK_SECONDS_DEFAULT))
    c0 = _hex_to_ffmpeg_color(palette.get("bg", "#0E0E12"))
    c1 = _hex_to_ffmpeg_color(palette.get("accent", "#4DA3FF"))
    lavfi = (
        f"gradients=s={TARGET_W}x{TARGET_H}:c0={c0}:c1={c1}:"
        f"x0=0:y0=0:x1={TARGET_W}:y1={TARGET_H}:"
        f"speed=0.02:duration={dur}:rate=30,format=yuv420p"
    )
    tmp = out_path + ".part"
    cmd = (
        _FFMPEG_NICE
        + ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
        + _FFMPEG_THREADS
        + ["-f", "lavfi", "-i", lavfi, "-t", f"{dur:.3f}",
           "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", tmp]
    )
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=True)
        if not _valid_file(tmp):
            raise BackgroundError("ffmpeg сгенерил пустой фон")
        os.replace(tmp, out_path)
    except subprocess.CalledProcessError as e:
        _rm_quiet(tmp)
        raise BackgroundError(f"ffmpeg gradient failed: {e.stderr}") from e
    except subprocess.TimeoutExpired as e:
        _rm_quiet(tmp)
        raise BackgroundError(f"ffmpeg gradient timeout: {e}") from e


def _rm_quiet(path: str) -> None:
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


# =====================================================================
# БЛОК 4 · Каскад resolve_background (команда→лига→ключи→generic ×2×2)
# =====================================================================
def resolve_background(index: int, role: str, bg_keywords, ctx: Optional[dict],
                       style: dict, duration_sec: float,
                       *, allow_video: bool = True,
                       exclude: Optional[set] = None,
                       prefer_video: bool = False,
                       bg_hint=None,
                       entity_hint: Optional[str] = None) -> SceneBackground:
    """
    Умный каскад: по queries из build_bg_query, каждый ×media_order ×2 источника,
    всё через мягкий фильтр качества. Первый прошедший — качаем и возвращаем.
    НИКОГДА не пусто — падение в генеративный градиент.
    """
    _ensure_dir(BG_CACHE_DIR)
    used = {os.path.abspath(p) for p in (exclude or set())}
    # Приоритет №0: настоящее лицо человека вместо стокового футболиста.
    ent = _entity_background(entity_hint, index, used)
    if ent is not None:
        return ent

    # Приоритет №1: реальная арена матча (Wikidata -> Commons).
    # Только для матчевых ролей — см. _VENUE_ROLES.
    venue = _venue_background(ctx, role, index, used)
    if venue is not None:
        return venue

    # football -> soccer ПЕРЕД походом в сток. Одна точка на все источники
    # запросов (bg_hint из банка, ключи LLM, role-generic).
    queries = [_to_soccer(q) for q in
               build_bg_query(role, bg_keywords, ctx, bg_hint=bg_hint)]
    media_order = list(_MEDIA_ORDER.get(role, ["video", "photo"]))
    # prefer_video двигает видео в начало очереди. Раньше для hook/pick_* стояло
    # ["photo","video"] — фото находилось всегда, и до футажа дело не доходило:
    # в кадре не двигалось ничего. Чередуем по сценам -> в ролике и фото, и видео.
    if prefer_video and "video" in media_order:
        media_order = ["video"] + [m for m in media_order if m != "video"]
    if not allow_video:
        media_order = [m for m in media_order if m != "video"] or ["photo"]

    # variant escalation: 0 -> лучший кандидат (и уже накопленный кэш),
    # 1..2 -> следующие по релевантности. Нужен, когда лучший уже занят
    # другой сценой ЭТОГО ЖЕ ролика.
    for variant in (0, 1, 2):
        for q in queries:
            wants = [w for w in q.lower().split() if len(w) > 2]
            for media in media_order:
                for source_fn in (_search_pexels, _search_pixabay):
                    # Pixabay видео не поддерживаем -> пропуск
                    if source_fn is _search_pixabay and media == "video":
                        continue
                    kind, ext = _kind_for(source_fn, media)
                    orient = "vertical" if source_fn is _search_pixabay else "portrait"

                    cache = _cached_path(kind, q, orient, ext, variant)
                    abs_cache = os.path.abspath(cache)
                    if abs_cache in used:
                        continue          # этот файл уже в ролике -> ищем дальше
                    if _valid_file(cache):
                        return SceneBackground(index, kind, cache, q, None, True)

                    hits = source_fn(q, media)
                    best = _pick(hits, wants, variant)
                    if not best:
                        continue
                    try:
                        _download(best["url"], cache)
                        return SceneBackground(index, kind, cache, q, best["url"], False)
                    except BackgroundError as e:
                        logger.warning("download failed (%s/%s) q=%r v%s: %s",
                                       kind, media, q, variant, e)
                        continue

    # --- абсолютный фолбэк: генеративный градиент ---
    palette = (style or {}).get("palette", {})
    gen_path = _cached_path(
        "generated",
        f"{(style or {}).get('key', 'minimal')}_{index}_{round(duration_sec or 0, 1)}",
        "portrait", "mp4",
    )
    _generate_gradient_bg(gen_path, duration_sec, palette, seed=index)
    return SceneBackground(index, "generated", gen_path, "", None, False)


# =====================================================================
# Публичный API: один фон на сцену (обратная совместимость сохранена)
# =====================================================================
def fetch_background_for_scene(
    index: int,
    bg_keywords,
    style: dict,
    duration_sec: float,
    *,
    allow_video: bool = True,
    role: Optional[str] = None,
    match_ctx: Optional[dict] = None,
    exclude: Optional[set] = None,
    prefer_video: bool = False,
    bg_hint=None,
    entity_hint: Optional[str] = None,
) -> SceneBackground:
    """
    Фон одной сцены. Если есть role/match_ctx -> умный каскад resolve_background.
    Иначе -> прежнее простое поведение через bg_keywords (плавная деградация,
    старые сцены/образование работают).
    """
    # умный путь: есть роль (и, желательно, ctx)
    if role:
        return resolve_background(
            index=index, role=role, bg_keywords=bg_keywords, ctx=match_ctx,
            style=style, duration_sec=duration_sec, allow_video=allow_video,
            exclude=exclude, prefer_video=prefer_video,
            bg_hint=bg_hint, entity_hint=entity_hint,
        )

    # --- LEGACY-путь (без роли): как было ---
    _ensure_dir(BG_CACHE_DIR)
    query = _first_keyword(bg_keywords)
    wants = [w for w in query.lower().split() if len(w) > 2]

    if allow_video:
        cache = _cached_path("pexels_video", query, "portrait", "mp4")
        if _valid_file(cache):
            return SceneBackground(index, "pexels_video", cache, query, None, True)
        best = _pick(_search_pexels(query, "video"), wants)
        if best:
            try:
                _download(best["url"], cache)
                return SceneBackground(index, "pexels_video", cache, query, best["url"], False)
            except BackgroundError as e:
                logger.warning("pexels video download failed, fallback: %s", e)

    cache = _cached_path("pexels_photo", query, "portrait", "jpg")
    if _valid_file(cache):
        return SceneBackground(index, "pexels_photo", cache, query, None, True)
    best = _pick(_search_pexels(query, "photo"), wants)
    if best:
        try:
            _download(best["url"], cache)
            return SceneBackground(index, "pexels_photo", cache, query, best["url"], False)
        except BackgroundError as e:
            logger.warning("pexels photo download failed, fallback: %s", e)

    cache = _cached_path("pixabay_photo", query, "vertical", "jpg")
    if _valid_file(cache):
        return SceneBackground(index, "pixabay_photo", cache, query, None, True)
    best = _pick(_search_pixabay(query, "photo"), wants)
    if best:
        try:
            _download(best["url"], cache)
            return SceneBackground(index, "pixabay_photo", cache, query, best["url"], False)
        except BackgroundError as e:
            logger.warning("pixabay photo download failed, fallback: %s", e)

    palette = (style or {}).get("palette", {})
    gen_path = _cached_path(
        "generated",
        f"{(style or {}).get('key', 'minimal')}_{index}_{round(duration_sec or 0, 1)}",
        "portrait", "mp4",
    )
    _generate_gradient_bg(gen_path, duration_sec, palette, seed=index)
    return SceneBackground(index, "generated", gen_path, "", None, False)


# =====================================================================
# Публичный API: фоны на все сцены (оркестратор)
# =====================================================================
@dataclass
class BackgroundsResult:
    scenes: list          # список dict (SceneBackground.as_dict)
    provider_stats: dict
    scene_count: int
    # Атрибуции фото Commons. Их ОБЯЗАН забрать caption.py в описание
    # поста: CC BY / CC BY-SA требуют указать автора и лицензию. Без
    # этого использование фото — нарушение, а не мелкая формальность.
    attributions: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "scenes": self.scenes,
            "provider_stats": self.provider_stats,
            "scene_count": self.scene_count,
            "attributions": self.attributions,
        }


def fetch_backgrounds_for_scenes(
    scenes: list,
    style: dict,
    *,
    allow_video: bool = True,
    progress_cb=None,
    exclude_paths: Optional[set] = None,   # файлы из ПРОШЛЫХ роликов
) -> BackgroundsResult:
    """
    По фону на сцену. Читает role/match_ctx/bg_keywords/duration_sec из сцены.
    role+match_ctx -> умный каскад; иначе -> legacy. Собирает манифест + статистику.
    """
    if not isinstance(scenes, list) or not scenes:
        raise BackgroundError("fetch_backgrounds_for_scenes: пустой список сцен")

    out: list = []
    stats: dict = {}
    total = len(scenes)
    used_paths: set = set()   # дедуп ВНУТРИ ролика: две сцены с одинаковой
                              # ролью давали один и тот же файл подряд
    # Файлы из ПРОШЛЫХ роликов. Ключ кэша = запрос+variant, поэтому один и
    # тот же запрос в новом ролике попадал в кэш-хит и возвращал тот же
    # файл — по базе один футаж встретился 24 раза на 49 файлов. Передавая
    # историю в exclude, мы заставляем каскад уйти на variant 1..2 и дальше
    # в новые запросы.
    history: set = {os.path.abspath(p) for p in (exclude_paths or set())}

    # Фото персоны — ОДНОЙ сцене, выбранной по приоритету роли (не первой
    # попавшейся). Иначе в ролике-цитате лицо автора уходит на hook, а на
    # quote_body, где звучит сама фраза, остаётся сток. Одно фото на ролик
    # намеренно: то же лицо во всех сценах выглядит заставкой, а не монтажом.
    entity_idx = pick_entity_scene(scenes)
    attributions: list = []
    # Запросы, уже израсходованные в ЭТОМ ролике. Хинтов в теме обычно 2,
    # сцен 3-5 -> при простой ротации третья сцена повторяла запрос первой
    # (job 28: сцены 0 и 2 обе ушли с «soccer passing training»). Файлы
    # разные благодаря дедупу путей, но тема визуально повторялась.
    used_queries: set = set()

    for i, scene in enumerate(scenes):
        sc = scene if isinstance(scene, dict) else {}
        bg_kw = sc.get("bg_keywords")
        role = sc.get("role")
        match_ctx = sc.get("match_ctx")
        dur = float(sc.get("duration_sec") or 0.0) or _GEN_FALLBACK_SECONDS_DEFAULT

        # Первая попытка — с полной историей (максимум разнообразия).
        # Если каскад не нашёл ничего нового, он свалился бы в генеративный
        # градиент: цветная заливка вместо фото — это хуже повтора. Поэтому
        # при неудаче повторяем БЕЗ истории, оставив только дедуп в ролике.
        bg = fetch_background_for_scene(
            index=i, bg_keywords=bg_kw, style=style, duration_sec=dur,
            allow_video=allow_video, role=role, match_ctx=match_ctx,
            exclude=used_paths | history,
            prefer_video=(i % 2 == 0),   # чередуем: видео/фото/видео/фото
            bg_hint=sc.get("bg_hint"),
            entity_hint=(sc.get("entity_hint") if i == entity_idx else None),
        )
        if bg.kind == "generated" and history:
            logger.info("bg: сцена %d -> градиент под history, повтор без неё", i)
            bg = fetch_background_for_scene(
                index=i, bg_keywords=bg_kw, style=style, duration_sec=dur,
                allow_video=allow_video, role=role, match_ctx=match_ctx,
                exclude=used_paths,
                prefer_video=(i % 2 == 0),
                bg_hint=sc.get("bg_hint"),
                entity_hint=(sc.get("entity_hint") if i == entity_idx else None),
            )
        out.append(bg.as_dict())
        used_paths.add(os.path.abspath(bg.path))
        stats[bg.kind] = stats.get(bg.kind, 0) + 1
        if bg.attribution and bg.attribution not in attributions:
            attributions.append(bg.attribution)

        if progress_cb:
            progress_cb(i + 1, total)

    return BackgroundsResult(scenes=out, provider_stats=stats, scene_count=total,
                             attributions=attributions)
