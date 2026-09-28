"""
services/video/music.py — выбор фоновой музыки по mood (Часть 4).

variety.build_variety() отдаёт music_mood (uplifting/tension/calm_ambient/
epic/energetic_beat). Здесь mood -> реальный трек из банка (uploads/music/,
собран scripts/fetch_music_bank.py, лицензия CC BY 4.0, Kevin MacLeod).

РОТАЦИЯ shuffle-bag: для mood держим "мешок" всех треков, выдаём по одному
до опустошения, затем пересобираем (новый перемешанный порядок). Любой трек
повторится не раньше, чем прозвучат ВСЕ остальные того же mood.

state: uploads/music/.rotation_state.json (переживает рестарты).
uuid-дедуп: трек в 2 mood закреплён за первым (по manifest).
Graceful: нет manifest/mood/файла -> None -> рендер без музыки (не падаем).
Чистый модуль: файловый I/O, без БД и сети.
"""
from __future__ import annotations
import json, os, random, logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)

_MUSIC_DIR = "uploads/music"
_MANIFEST = os.path.join(_MUSIC_DIR, "manifest.json")
_STATE = os.path.join(_MUSIC_DIR, ".rotation_state.json")


@dataclass(frozen=True)
class MusicTrack:
    path: str
    file: str
    mood: str
    title: str
    attribution: str


def _abs(p: str) -> str:
    return p if os.path.isabs(p) else os.path.abspath(p)


def _load_manifest() -> list:
    mf = _abs(_MANIFEST)
    if not os.path.isfile(mf):
        logger.warning("music: manifest %r нет -> без музыки", _MANIFEST)
        return []
    try:
        with open(mf, encoding="utf-8") as f:
            data = json.load(f)
        tracks = data.get("tracks") if isinstance(data, dict) else None
        return tracks if isinstance(tracks, list) else []
    except (OSError, json.JSONDecodeError) as e:
        logger.warning("music: manifest нечитаем (%s) -> без музыки", e)
        return []


def _by_mood_deduped() -> dict:
    tracks = _load_manifest()
    seen = set()
    grouped: dict = {}
    for t in tracks:
        uuid = t.get("uuid")
        if uuid and uuid in seen:
            continue
        mood, file = t.get("mood"), t.get("file")
        if not mood or not file:
            continue
        if not os.path.isfile(_abs(os.path.join(_MUSIC_DIR, file))):
            logger.warning("music: файла %r нет -> пропуск", file)
            continue
        if uuid:
            seen.add(uuid)
        grouped.setdefault(mood, []).append(t)
    return grouped


def _load_state() -> dict:
    st = _abs(_STATE)
    if not os.path.isfile(st):
        return {}
    try:
        with open(st, encoding="utf-8") as f:
            return json.load(f) or {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_state(state: dict) -> None:
    st = _abs(_STATE); tmp = st + ".part"
    try:
        os.makedirs(os.path.dirname(st), exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        os.replace(tmp, st)
    except OSError as e:
        logger.warning("music: state не сохранён (%s)", e)


def pick_track(mood: str, *, seed: Optional[int] = None) -> Optional[MusicTrack]:
    if not mood:
        return None
    pool = _by_mood_deduped().get(mood)
    if not pool:
        logger.info("music: нет треков mood=%r -> без музыки", mood)
        return None
    by_file = {t["file"]: t for t in pool}
    files_now = list(by_file.keys())

    state = _load_state()
    bag = [f for f in (state.get(mood) or []) if f in by_file]
    if not bag:
        bag = list(files_now)
        (random.Random(seed) if seed is not None else random.Random()).shuffle(bag)

    chosen = bag.pop(0)
    state[mood] = bag
    _save_state(state)

    t = by_file[chosen]
    return MusicTrack(
        path=_abs(os.path.join(_MUSIC_DIR, chosen)),
        file=chosen, mood=mood,
        title=t.get("title", ""),
        attribution=t.get("attribution", ""),
    )
