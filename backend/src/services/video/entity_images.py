"""
services/video/entity_images.py — ФОТО ПЕРСОН (игроки/тренеры) для фонов.

ЗАДАЧА: «картинка = тема». Когда ролик про Салаха или Алонсо, в кадре должен
быть ОН, а не абстрактный стоковый футболист. Сток этого не даёт в принципе:
у Pexels/Pixabay нет прав на изображения действующих игроков.

ПОЧЕМУ НЕ GOOGLE IMAGES (решение принято осознанно):
  1. Права. Пресс-фото футболистов — Getty/Reuters/AP/Imago, у них авто-матчинг
     на YouTube и Meta. Последствие — не письмо юриста, а copyright strike.
     Три страйка = удаление канала со всей историей. Актив видео-фабрики — это
     и есть каналы; терять их ради картинки нельзя.
  2. Техника. Google Images API закрыт с 2011. Остаётся скрейпинг: капчи, бан
     IP сервера, поломка при смене вёрстки -> хрупкий узел в конвейере.
  3. Качество. Из выдачи приходит горизонтальное 800x450 с логотипом агентства
     и чужой обрезкой. В вертикали 1080x1920 это чёрные поля или кроп по лицу —
     выглядит как пиратский паблик.

ЧТО ДЕЛАЕМ ВМЕСТО: Wikidata -> Wikimedia Commons.
  Wikidata: свойство P18 (image) у персоны -> файл на Commons -> свободная
  лицензия (PD / CC BY / CC BY-SA). Проверка 28.08.2026: фото нашлось у 7 из 8
  тестовых персон (Салах, Алонсо, Палмер, Кейн, Э. Фернандес, Эмери, Ямаль),
  пропорции h/w 1.26-1.79 — вертикальные, под 1080x1920 ложатся без полей.

⚠️ SHARE-ALIKE. Часть фото под CC BY-SA. Строго по букве лицензии ролик,
  содержащий такое фото, — производное произведение, и SA требует открыть
  ролик под той же лицензией. На практике фотографы Commons это не
  преследуют, авто-детекта у платформ нет. Риск ненулевой, но несопоставимо
  ниже, чем у пресс-фото. Переключатель ALLOW_SHARE_ALIKE ниже: False
  оставляет только PD/CC0/CC-BY (и тогда слой почти не работает — из 8 персон
  проходит 1). Осознанный выбор, а не умолчание по недосмотру.

АТРИБУЦИЯ ОБЯЗАТЕЛЬНА и для CC BY, и для CC BY-SA: автор + лицензия + ссылка.
  attribution_line() отдаёт готовую строку — вызывающий кладёт её в описание
  поста тем же механизмом, что уже используется для музыки (caption.py).

ФИЛЬТР СУЩНОСТЕЙ. Берём только P31=Q5 (человек) И P641=Q2736 (футбол).
  Без него поиск по заголовку новости притащит клуб («Manchester City» тоже
  имеет P641=Q2736) или город. Проверено: «Rodri» без фильтра давал тёзок
  без фото.

Кэш: assets/people/{qid}.{ext} + .json со сведениями о лицензии. Скачали раз —
навсегда. Отрицательный результат кэшируется в Redis на неделю, чтобы не
долбить API одним и тем же именем на каждом ролике.

Graceful: любая ошибка -> None. Фон возьмётся из стока, как раньше.
Ни БД, ни нашего API.
"""
from __future__ import annotations

import json
import logging
import os
import re
import unicodedata
from dataclasses import dataclass, asdict
from typing import Optional

import httpx
import redis

from src.config import settings

logger = logging.getLogger(__name__)

# --- Политика лицензий -------------------------------------------------
# True  -> используем и CC BY-SA (доступно ~7 из 8 персон), атрибуция обязательна.
# False -> только PD/CC0/CC-BY (безопаснее юридически, но слой почти пуст).
ALLOW_SHARE_ALIKE = True

_LICENSE_OK_ALWAYS = ("public domain", "cc0", "cc-zero", "cc by 1", "cc by 2",
                      "cc by 3", "cc by 4")
_LICENSE_SHARE_ALIKE = ("cc by-sa", "cc-by-sa", "gfdl")

# --- API -------------------------------------------------------------
_WD_API = "https://www.wikidata.org/w/api.php"
_COMMONS_API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia требует содержательный User-Agent, иначе отдаёт 403.
_UA = "QuantBetBot/1.0 (https://quantbet.ru; video-factory) httpx"
_HTTP_TIMEOUT = 15.0
_DOWNLOAD_TIMEOUT = 45.0

# Wikidata QID
# entity_hint может быть прямым идентификатором Wikidata (Q1354960).
_QID_RE = re.compile(r"[Qq]\d{1,12}")

_Q_HUMAN = "Q5"            # instance of: human
_Q_FOOTBALL = "Q2736"      # sport: association football
# instance of: стадион / арена / спортивное сооружение. Набор, а не одно
# значение: у арен P31 заполняют по-разному, одним QID половина не ловится.
_Q_STADIUM = ("Q483110", "Q641226", "Q1076486")
_P_HOME_VENUE = "P115"     # клуб -> домашняя арена
# Фон занимает весь кадр: узкие снимки растягиваются в кашу.
_VENUE_MIN_WIDTH = 800

# --- Кэш --------------------------------------------------------------
PEOPLE_DIR = "assets/people"
VENUES_DIR = "assets/venues"
_NEG_KEY = "qb:video:entity_img:miss:{slug}"
_NEG_TTL = 7 * 24 * 3600   # неделя: у персоны вряд ли внезапно появится фото

try:
    redis_client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
except Exception as e:  # noqa: BLE001 — Redis не критичен для этого модуля
    logger.warning("entity_images: Redis недоступен (%s) -> без негативного кэша", e)
    redis_client = None


@dataclass
class PersonImage:
    """Фото персоны + всё, что нужно для легального использования."""
    qid: str
    name: str
    path: str
    width: int
    height: int
    license: str
    author: str
    source_url: str
    share_alike: bool

    def as_dict(self) -> dict:
        return asdict(self)

    @property
    def is_portrait(self) -> bool:
        """Вертикальное фото ложится в 1080x1920 без агрессивного кропа."""
        return self.height >= self.width


# =====================================================================
# Извлечение имён из текста
# =====================================================================
# Служебные слова: турниры, клубы-как-слова, месяцы, дни. Всё, что при поиске
# уводит в сторону от персоны. Клубы дополнительно отсекает фильтр P31=Q5.
_STOP_TOKENS = {
    "premier", "league", "champions", "europa", "conference", "cup", "fa",
    "world", "euro", "uefa", "fifa", "serie", "liga", "bundesliga", "ligue",
    "united", "city", "town", "county", "athletic", "rovers", "wanderers",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday",
    "sunday", "january", "february", "march", "april", "may", "june", "july",
    "august", "september", "october", "november", "december",
    "the", "and", "for", "with", "his", "her", "but", "not", "you", "who",
    "лига", "чемпионов", "кубок", "чемпионат", "премьер", "россии", "англии",
    "испании", "италии", "германии", "франции", "матч", "тур", "сезон",
}

# Персона: 2-3 слова с заглавной. Одно слово даёт слишком много шума
# («Chelsea», «Arsenal»), поэтому одиночки не берём.
_NAME_LATIN = re.compile(r"\b([A-Z][a-zà-öø-ÿ'’\-]{2,}(?:\s+[A-Z][a-zà-öø-ÿ'’\-]{2,}){1,2})\b")
# {0,2} — одно, два или три слова: «Мареска», «Игорь Акинфеев».
# Раньше стояло {1,2} (минимум ДВА слова), и одиночные фамилии из русских
# заголовков («Мареска в «Ман Сити» начал...») не находились вовсе.
# Одиночные токены фильтрует _ru_stop_single: клубы и термины отсеиваются.
_NAME_CYR = re.compile(r"\b([А-ЯЁ][а-яё'’\-]{2,}(?:\s+[А-ЯЁ][а-яё'’\-]{2,}){0,2})\b")

# В русских текстах клубы пишут в кавычках-ёлочках («Спартак»), персон — без.
# Вырезаем содержимое кавычек до поиска имён: дешёвый и точный отсев клубов.
_QUOTED = re.compile(r"[«\"“][^»\"”]{1,60}[»\"”]")

# Притяжательный падеж прилипал к имени: из "Man City ready to meet
# Chelsea's Enzo Fernandez demand" извлекалось "Chelsea's Enzo Fernandez",
# и Wikidata такую строку не находила. Владельца выбрасываем целиком.
_POSSESSIVE = re.compile(r"\b[A-Z][A-Za-zà-öø-ÿ]+['’]s\b")


# Стоп-слова для ОДИНОЧНЫХ кириллических токенов. Без этого списка
# «Ливерпуль», «Кубок», «Динамо» проходили бы как кандидаты в имена.
# Двусловные кандидаты («Игорь Акинфеев») стоп-листом не фильтруются —
# они почти всегда имя+фамилия.
_RU_STOP_CYR = frozenset({
    "премьер", "лига", "кубок", "чемпионат", "суперкубок", "финал", "матч",
    "команд", "обзор", "стартовые", "составы", "тур", "гол", "видео",
    "россия", "англия", "испания", "италия", "германия", "франция", "украина",
    "динамо", "спартак", "зенит", "локомотив", "краснодар", "ростов",
    "рубин", "ахмат", "акрон", "балтика", "оренбург", "пари", "крылья",
    "барселона", "реал", "мадрид", "мюнхен", "бавария", "милан", "интер",
    "ювентус", "рома", "наполи", "аякс", "порту", "бенфика", "селтик",
    "челси", "арсенал", "ливерпуль", "тоттенхэм", "эвертон", "фулхэм",
    "ньюкасл", "брайтон", "сити", "юнайтед", "манчестер", "вильярреал",
    "рпл", "апл", "уефа", "фифа", "рфс", "цска", "пфк", "фк",
})


# Слова, которые стоят в начале предложения с заглавной и потому выглядят
# как имя. Живой прогон (job 30, ролик про форму Барселоны) дал кандидатов
# ['Прекрасная', 'Найк', 'Барселоны', 'Это', 'Лионеля Месси'] — настоящее
# имя оказалось ПЯТЫМ, а в entity_hint ушло первое слово текста.
_RU_STOP_EXTRA = frozenset({
    "прекрасная", "прекрасный", "это", "когда", "теперь", "жаль", "дизайнеры",
    "форма", "самое", "фанаты", "здесь", "именно", "просто", "правда",
    "конечно", "кстати", "смотри", "внимание", "итак", "однако", "поэтому",
    "сегодня", "вчера", "завтра", "главное", "проблема", "результат",
    "статистика", "команда", "матч", "игра", "сезон", "клуб", "тренер",
})


def _ru_stop_single(cand: str) -> bool:
    """True если ОДИНОЧНЫЙ кириллический токен надо отбросить."""
    parts = cand.split()
    if len(parts) >= 2:
        return False  # «Игорь Акинфеев» — почти всегда человек
    tok = parts[0].lower()
    if tok in _RU_STOP_CYR or tok in _RU_STOP_EXTRA:
        return True
    # Составные через дефис: «Премьер-лига» — один токен, но обе половины
    # стоп-слова. Проверяем части отдельно (фамилии типа «Иванов-Петров»
    # так не отсеются: их частей в стоп-листе нет).
    if "-" in tok:
        return any(p in _RU_STOP_CYR for p in tok.split("-"))
    return False


def extract_person_candidates(text: str, limit: int = 6) -> list[str]:
    """
    Кандидаты в имена персон из текста (заголовок/лид новости).
    Порядок сохраняется: первым идёт тот, кто упомянут раньше — обычно
    главный герой материала.
    """
    if not text:
        return []
    cleaned = _POSSESSIVE.sub(" ", _QUOTED.sub(" ", str(text)))

    out: list[str] = []
    seen: set = set()
    for rx in (_NAME_LATIN, _NAME_CYR):
        for m in rx.finditer(cleaned):
            cand = re.sub(r"\s+", " ", m.group(1)).strip()
            toks = [t.lower() for t in cand.split()]
            if any(t in _STOP_TOKENS for t in toks):
                continue
            if rx is _NAME_CYR and _ru_stop_single(cand):
                continue
            key = cand.lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(cand)

    # Ранжирование. Раньше порядок был «как в тексте», и однословный мусор
    # из начала предложения всегда обгонял настоящее имя. «Лионель Месси»
    # (два слова) — почти наверняка человек; «Найк» (одно слово) — почти
    # наверняка нет. Внутри группы порядок текста сохраняем: кто упомянут
    # раньше, тот вероятнее главный герой.
    # Позицию фиксируем ДО сортировки: list.sort() на время работы очищает
    # список, поэтому out.index() внутри key падает ValueError.
    order = {c: i for i, c in enumerate(out)}
    out.sort(key=lambda c: (len(c.split()) < 2, order[c]))
    return out[:limit]


# =====================================================================
# Wikidata / Commons
# =====================================================================
# Кириллица -> латиница. Два повода: (1) файл «месси.jpg» попадал в
# ffmpeg-фильтры, где не-ASCII путь ломает экранирование; (2) «Месси» и
# «Lionel Messi» давали ДВА файла на одного человека (проверка 29.08.2026:
# в assets/people лежали и lionel_messi.jpg, и месси.jpg).
_TRANSLIT = str.maketrans({
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "c", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
})


def _slug(name: str) -> str:
    n = unicodedata.normalize("NFKD", name or "")
    n = "".join(c for c in n if not unicodedata.combining(c)).lower().strip()
    n = n.translate(_TRANSLIT)
    return re.sub(r"[^a-z0-9]+", "_", n).strip("_") or "unknown"


# Русские падежные окончания. В тексте имя почти всегда в косвенном падеже:
# «прорыв Лионеля Месси» -> поиск по «Лионеля Месси» не находил НИЧЕГО,
# хотя «Месси» находил Q615 сразу (проверка 29.08.2026).
_RU_ENDINGS = ("ого", "его", "ому", "ему", "ыми", "ими", "ая", "ой", "ом",
               "ем", "ым", "им", "ах", "ях", "ов", "ев", "а", "я", "у", "ю",
               "е", "ы", "и", "о", "ем")


def _denominate(tok: str) -> str:
    """Грубая нормализация падежа: «Лионеля» -> «Лионел». Только для RU."""
    low = tok.lower()
    if not any("а" <= c <= "я" or c == "ё" for c in low) or len(tok) < 5:
        return tok
    for end in sorted(_RU_ENDINGS, key=len, reverse=True):
        if low.endswith(end) and len(tok) - len(end) >= 4:
            return tok[: len(tok) - len(end)]
    return tok


def _name_variants(name: str) -> list[str]:
    """
    Варианты написания для поиска, от точного к грубому:
      «Лионеля Месси» -> [«Лионеля Месси», «Месси», «Лионел Месси»]
    Wikidata ищет по подстроке, поэтому усечённая основа тоже срабатывает.
    """
    name = (name or "").strip()
    if not name:
        return []
    out = [name]
    toks = name.split()
    if len(toks) >= 2:
        # Фамилия отдельно: она в тексте чаще стоит в форме, близкой к
        # именительному, и Wikidata по ней попадает точнее.
        if toks[-1] not in out:
            out.append(toks[-1])
        stem = " ".join(_denominate(t) for t in toks)
        if stem != name:
            out.append(stem)
    else:
        d = _denominate(name)
        if d != name:
            out.append(d)
    return out


def _get_json(url: str, params: dict) -> Optional[dict]:
    try:
        r = httpx.get(url, params=params, timeout=_HTTP_TIMEOUT,
                      headers={"User-Agent": _UA}, follow_redirects=True)
        r.raise_for_status()
        return r.json()
    except Exception as e:  # noqa: BLE001 — недоступность API штатна
        logger.warning("entity_images: запрос %s не удался: %s", url, e)
        return None


def _search_entities(name: str, lang: str = "en", limit: int = 10) -> list[str]:
    """QID-кандидаты по имени. Пустой список при любой проблеме."""
    d = _get_json(_WD_API, {
        "action": "wbsearchentities", "search": name, "language": lang,
        "uselang": lang, "type": "item", "limit": limit, "format": "json",
    })
    if not d:
        return []
    return [x["id"] for x in d.get("search", []) if x.get("id")]


def _claim_ids(claims: dict, prop: str) -> list[str]:
    """Значения-сущности свойства (Q-идентификаторы)."""
    out = []
    for c in claims.get(prop, []) or []:
        v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if isinstance(v, dict) and v.get("id"):
            out.append(v["id"])
    return out


def _claim_str(claims: dict, prop: str) -> Optional[str]:
    """Первое строковое значение свойства (для P18 — имя файла)."""
    for c in claims.get(prop, []) or []:
        v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if isinstance(v, str) and v.strip():
            return v.strip()
    return None


def _pick_football_human(qids: list[str]) -> Optional[tuple[str, str]]:
    """
    Из кандидатов выбирает первого, кто ЧЕЛОВЕК и связан с ФУТБОЛОМ и у кого
    есть фото. Возвращает (qid, имя файла на Commons) или None.

    Двойной фильтр обязателен: P641=Q2736 есть и у клубов («Manchester City»),
    а P31=Q5 есть у любого человека. Только вместе они дают футболиста.
    """
    if not qids:
        return None
    d = _get_json(_WD_API, {
        "action": "wbgetentities", "ids": "|".join(qids[:10]),
        "props": "claims", "format": "json",
    })
    if not d:
        return None
    entities = d.get("entities", {}) or {}
    # limit=5 не хватало: короткое прозвище («Rodri») стоит у игрока в
    # алиасах, а верх выдачи занимают тёзки без фото (проверка 28.08.2026).
    for qid in qids[:10]:                 # порядок выдачи поиска = релевантность
        ent = entities.get(qid)
        if not ent:
            continue
        claims = ent.get("claims", {}) or {}
        if _Q_HUMAN not in _claim_ids(claims, "P31"):
            continue
        sports = _claim_ids(claims, "P641")
        occupations = _claim_ids(claims, "P106")
        # P641 надёжнее, но у части тренеров его нет — тогда смотрим род занятий.
        is_football = (_Q_FOOTBALL in sports) or any(
            o in ("Q937857", "Q628099") for o in occupations
        )
        if not is_football:
            continue
        fname = _claim_str(claims, "P18")
        if fname:
            return qid, fname
    return None


def _license_allowed(lic: str) -> tuple[bool, bool]:
    """(разрешена?, share_alike?) по названию лицензии из Commons."""
    l = (lic or "").lower()
    sa = any(k in l for k in _LICENSE_SHARE_ALIKE)
    if sa:
        return ALLOW_SHARE_ALIKE, True
    if any(k in l for k in _LICENSE_OK_ALWAYS):
        return True, False
    # Неизвестная лицензия -> не рискуем.
    return False, False


_HTML_TAGS = re.compile(r"<[^>]+>")


def _commons_info(fname: str) -> Optional[dict]:
    """URL, размеры, лицензия и автор файла на Commons."""
    d = _get_json(_COMMONS_API, {
        "action": "query", "titles": f"File:{fname}", "prop": "imageinfo",
        "iiprop": "url|size|extmetadata", "format": "json",
    })
    if not d:
        return None
    for p in (d.get("query", {}).get("pages", {}) or {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        if not ii.get("url"):
            continue
        em = ii.get("extmetadata", {}) or {}
        author = _HTML_TAGS.sub("", (em.get("Artist") or {}).get("value", "") or "")
        return {
            "url": ii["url"],
            "descr_url": ii.get("descriptionurl") or "",
            "width": int(ii.get("width") or 0),
            "height": int(ii.get("height") or 0),
            "license": (em.get("LicenseShortName") or {}).get("value", "") or "",
            "author": re.sub(r"\s+", " ", author).strip()[:80],
        }
    return None


def _download(url: str, dest: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    tmp = dest + ".part"
    try:
        with httpx.stream("GET", url, timeout=_DOWNLOAD_TIMEOUT,
                          headers={"User-Agent": _UA}, follow_redirects=True) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for chunk in r.iter_bytes(chunk_size=65536):
                    if chunk:
                        f.write(chunk)
        if not os.path.exists(tmp) or os.path.getsize(tmp) < 2048:
            raise RuntimeError("файл пуст")
        os.replace(tmp, dest)
    except Exception as e:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise RuntimeError(f"download failed {url}: {e}") from e


def _neg_get(slug: str) -> bool:
    if redis_client is None:
        return False
    try:
        return bool(redis_client.get(_NEG_KEY.format(slug=slug)))
    except Exception:  # noqa: BLE001
        return False


def _neg_set(slug: str) -> None:
    if redis_client is None:
        return
    try:
        redis_client.setex(_NEG_KEY.format(slug=slug), _NEG_TTL, "1")
    except Exception:  # noqa: BLE001
        pass


# =====================================================================
# Публичный API
# =====================================================================
def get_person_image(name: str, lang: str = "en") -> Optional[PersonImage]:
    """
    Фото персоны по имени. None, если персона не найдена, не футболист,
    без фото или под лицензией, которую политика не разрешает.

    Кэш на диске: повторный вызов не ходит в сеть вообще.
    """
    if not name or not name.strip():
        return None
    slug = _slug(name)

    # 1) кэш на диске (вместе со сведениями о лицензии)
    meta_path = os.path.join(PEOPLE_DIR, f"{slug}.json")
    if os.path.isfile(meta_path):
        try:
            data = json.load(open(meta_path, encoding="utf-8"))
            if os.path.isfile(data.get("path", "")):
                return PersonImage(**data)
        except Exception:  # noqa: BLE001 — битый кэш перезапишем
            pass

    # 2) отрицательный кэш: не долбим API одним и тем же именем
    if _neg_get(slug):
        return None

    # 3) Wikidata. Прямой QID в качестве имени — точное попадание без поиска.
    # Нужен для банков: текстовый поиск по псевдониму («Rodri», «Xavi») —
    # лотерея, в топе выдачи сидят тёзки без фото. QID снимает вопрос
    # навсегда и стоит одну строку в данных.
    if _QID_RE.fullmatch(name.strip()):
        qids = [name.strip().upper()]
    else:
        # Перебираем варианты написания, а не только исходную форму:
        # падежное «Лионеля Месси» иначе не находится вообще.
        qids = []
        for variant in _name_variants(name):
            for q in _search_entities(variant, lang=lang):
                if q not in qids:
                    qids.append(q)
    if lang != "en" and not _QID_RE.fullmatch(name.strip()):
        qids += [q for q in _search_entities(name, lang="en") if q not in qids]
    found = _pick_football_human(qids)
    if not found:
        # Прозвища («Rodri», «Pedri») размывают выдачу: уточняем род занятий,
        # чтобы Wikidata подняла футболиста над однофамильцами.
        alt = [q for q in _search_entities(f"{name} footballer", lang="en")
               if q not in qids]
        if alt:
            found = _pick_football_human(alt)
    if not found:
        logger.info("entity_images: не футболист/не найден: %r", name)
        _neg_set(slug)
        return None
    qid, fname = found

    # 4) Commons + лицензия
    info = _commons_info(fname)
    if not info:
        _neg_set(slug)
        return None
    allowed, share_alike = _license_allowed(info["license"])
    if not allowed:
        logger.info("entity_images: %r отклонён по лицензии %r", name, info["license"])
        _neg_set(slug)
        return None

    ext = (os.path.splitext(info["url"])[1] or ".jpg").lower()
    if ext not in (".jpg", ".jpeg", ".png"):
        ext = ".jpg"
    # Имя файла по QID, а не по написанию: «Месси» и «Lionel Messi» — один
    # и тот же Q615, и качать его дважды незачем. Плюс QID всегда ASCII.
    dest = os.path.join(PEOPLE_DIR, f"{qid.lower()}{ext}")
    try:
        _download(info["url"], dest)
    except RuntimeError as e:
        logger.warning("entity_images: скачивание %r упало: %s", name, e)
        return None

    img = PersonImage(
        qid=qid, name=name, path=dest,
        width=info["width"], height=info["height"],
        license=info["license"], author=info["author"],
        source_url=info["descr_url"] or info["url"],
        share_alike=share_alike,
    )
    try:
        os.makedirs(PEOPLE_DIR, exist_ok=True)
        json.dump(img.as_dict(), open(meta_path, "w", encoding="utf-8"),
                  ensure_ascii=False)
    except OSError:
        pass

    logger.info("entity_images: %r -> %s (%dx%d, %s)",
                name, dest, img.width, img.height, img.license)
    return img


def _pick_venue(qids: list[str]) -> Optional[tuple[str, str]]:
    """
    (qid_арены, имя файла на Commons) или None.

    Два входа: сущность сама арена -> её P18; сущность клуб -> P115 -> P18
    домашней арены. Клубы отдаём вторым запросом пакетом, чтобы не ходить
    в API по одному.
    """
    if not qids:
        return None
    d = _get_json(_WD_API, {"action": "wbgetentities", "ids": "|".join(qids[:10]),
                            "props": "claims", "format": "json"})
    if not d:
        return None
    entities = d.get("entities", {}) or {}
    venue_qids: list[str] = []
    for qid in qids[:10]:
        ent = entities.get(qid)
        if not ent:
            continue
        claims = ent.get("claims", {}) or {}
        if any(t in _Q_STADIUM for t in _claim_ids(claims, "P31")):
            fname = _claim_str(claims, "P18")
            if fname:
                return qid, fname
            continue
        for v in _claim_ids(claims, _P_HOME_VENUE):
            if v not in venue_qids:
                venue_qids.append(v)
    if not venue_qids:
        return None
    d2 = _get_json(_WD_API, {"action": "wbgetentities", "ids": "|".join(venue_qids[:10]),
                             "props": "claims", "format": "json"})
    if not d2:
        return None
    ents2 = d2.get("entities", {}) or {}
    for vq in venue_qids[:10]:
        fname = _claim_str((ents2.get(vq) or {}).get("claims", {}) or {}, "P18")
        if fname:
            return vq, fname
    return None


def get_venue_image(name: str, lang: str = "en") -> Optional[PersonImage]:
    """
    Фото домашней арены по названию клуба (или самой арены). None при любой
    неудаче — вызывающий падает в сток.

    Кэш и лицензионная политика — те же, что у персон.
    """
    if not name or not name.strip():
        return None
    slug = _slug(name)
    meta_path = os.path.join(VENUES_DIR, f"{slug}.json")
    if os.path.isfile(meta_path):
        try:
            data = json.load(open(meta_path, encoding="utf-8"))
            if os.path.isfile(data.get("path", "")):
                return PersonImage(**data)
        except Exception:  # noqa: BLE001 — битый кэш перезапишем
            pass

    # Ключ с префиксом: «Монако» как клуб и как персона — разные промахи.
    neg_slug = f"venue:{slug}"
    if _neg_get(neg_slug):
        return None

    if _QID_RE.fullmatch(name.strip()):
        qids = [name.strip().upper()]
    else:
        qids = list(_search_entities(name, lang=lang))
        for extra in (f"{name} stadium", f"{name} football club"):
            for q in _search_entities(extra, lang="en"):
                if q not in qids:
                    qids.append(q)
    found = _pick_venue(qids)
    if not found:
        logger.info("entity_images: арена не найдена: %r", name)
        _neg_set(neg_slug)
        return None
    qid, fname = found

    info = _commons_info(fname)
    if not info:
        _neg_set(neg_slug)
        return None
    allowed, share_alike = _license_allowed(info["license"])
    if not allowed:
        logger.info("entity_images: арена %r отклонена по лицензии %r",
                    name, info["license"])
        _neg_set(neg_slug)
        return None
    if int(info.get("width") or 0) < _VENUE_MIN_WIDTH:
        logger.info("entity_images: арена %r мала (%spx) -> сток",
                    name, info.get("width"))
        _neg_set(neg_slug)
        return None

    ext = (os.path.splitext(info["url"])[1] or ".jpg").lower()
    if ext not in (".jpg", ".jpeg", ".png"):
        ext = ".jpg"
    dest = os.path.join(VENUES_DIR, f"{qid.lower()}{ext}")
    try:
        _download(info["url"], dest)
    except RuntimeError as e:
        logger.warning("entity_images: скачивание арены %r упало: %s", name, e)
        return None

    img = PersonImage(
        qid=qid, name=name, path=dest,
        width=info["width"], height=info["height"],
        license=info["license"], author=info["author"],
        source_url=info["descr_url"] or info["url"],
        share_alike=share_alike,
    )
    try:
        os.makedirs(VENUES_DIR, exist_ok=True)
        json.dump(img.as_dict(), open(meta_path, "w", encoding="utf-8"),
                  ensure_ascii=False)
    except OSError:
        pass
    logger.info("entity_images: арена %r -> %s (%dx%d, %s)",
                name, dest, img.width, img.height, img.license)
    return img


def find_images_for_text(
    text: str,
    lang: str = "en",
    max_persons: int = 2,
    max_lookups: int = 4,
) -> list[PersonImage]:
    """
    Фото персон, упомянутых в тексте (заголовок+лид новости).

    max_lookups ограничивает число обращений к Wikidata на один вызов:
    в заголовке легко набирается 6 кандидатов, и без лимита рендер одной
    сцены упирался бы в сеть на десяток секунд.
    """
    found: list[PersonImage] = []
    lookups = 0
    for cand in extract_person_candidates(text):
        if len(found) >= max_persons or lookups >= max_lookups:
            break
        lookups += 1
        img = get_person_image(cand, lang=lang)
        if img:
            found.append(img)
    return found


def _clean_author(raw) -> str:
    """
    Автор из метаданных Commons бывает склеен дважды: поле Artist приходит
    как HTML со вложенными тегами, и парсер выдавал «Unknown authorUnknown
    author» (реальный случай — фото Пеле, job 27). Схлопываем точный дубль
    и приводим типовое «Unknown author» к человекочитаемому виду.
    """
    s = " ".join(str(raw or "").split())
    if not s:
        return ""
    # Точный дубль без разделителя: XX -> X
    half = len(s) // 2
    if len(s) % 2 == 0 and s[:half] == s[half:]:
        s = s[:half]
    # Дубль через разделитель: «El Gráfico El Gráfico» (4 токена, не 2).
    # Ищем середину по СЛОВАМ: если левая половина == правой, берём одну.
    for sep in (", ", " "):
        parts = s.split(sep)
        if len(parts) >= 2 and len(parts) % 2 == 0:
            h = len(parts) // 2
            if parts[:h] == parts[h:]:
                s = sep.join(parts[:h])
                break
    if s.lower() in ("unknown author", "unknown", "author unknown"):
        return "автор неизвестен"
    return s


def attribution_line(img: PersonImage) -> str:
    """
    Строка атрибуции для описания поста. Обязательна для CC BY и CC BY-SA:
    автор + название лицензии + ссылка на файл. Кладётся туда же, где
    уже живёт атрибуция музыки (caption.py).
    """
    author = _clean_author(img.author) or "Wikimedia Commons"
    return f"Фото: {author} / {img.license} — {img.source_url}"


def attribution_block(images: list) -> str:
    """Несколько атрибуций одним блоком (по строке на фото)."""
    return "\n".join(attribution_line(i) for i in images if isinstance(i, PersonImage))
