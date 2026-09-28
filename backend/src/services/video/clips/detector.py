"""
QuantBet Clips — детектор сцен и событий.

PySceneDetect  → временные отрезки сцен из raw-хайлайта.
faster-whisper → транскрипт комментатора → keyword-детектор событий.

Whisper singleton: импортируем _get_model() из subtitles.py — не создаём
второй экземпляр (два WhisperModel base = >1 ГБ RAM напрасно).
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from scenedetect import open_video, SceneManager
from scenedetect.detectors import ContentDetector

from src.services.video.subtitles import _get_model as _get_whisper_model

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Keyword detection — без ML, только словарь
# ---------------------------------------------------------------------------
EVENT_KEYWORDS: dict[str, dict[str, list[str]]] = {
    "goal": {
        "ru": ["гол", "забил", "забивает", "счёт", "мяч в сетке"],
        "en": ["goal", "scores", "goooal", "it's in", "what a goal"],
        "de": ["tor", "trifft"],
        "es": ["gol", "marca", "golazo"],
        "fr": ["but", "marque"],
        "pt": ["gol", "golaço"],
    },
    "penalty": {
        "ru": ["пенальти", "11-метровый", "одиннадцатиметровый"],
        "en": ["penalty", "spot kick", "from the spot"],
        "de": ["elfmeter"],
        "es": ["penalti", "penal"],
        "fr": ["pénalty", "penalty"],
    },
    "red_card": {
        "ru": ["красная", "удаление", "удалён", "до свидания"],
        "en": ["red card", "sent off", "early shower", "off he goes"],
        "de": ["rote karte", "platzverweis"],
        "es": ["tarjeta roja", "expulsado"],
        "fr": ["carton rouge", "expulsé"],
    },
    "save": {
        "ru": ["сейв", "вратарь спас", "отбил", "парировал"],
        "en": ["save", "stops", "brilliant stop", "keeper denies"],
        "de": ["parade", "hält"],
        "es": ["parada", "atajada"],
        "fr": ["arrêt", "parade"],
    },
    "var": {
        "all": ["var", "video review", "видеопросмотр", "видеоарбитр"],
    },
    "near_miss": {
        "ru": ["штанга", "перекладина", "мимо", "чуть не"],
        "en": ["post", "crossbar", "off the bar", "just wide", "so close"],
        "de": ["pfosten", "latte"],
        "es": ["palo", "travesaño"],
        "fr": ["poteau", "barre"],
    },
}

# Приоритет события → итоговый score (выше = важнее)
EVENT_PRIORITY: dict[str, float] = {
    "goal":      10.0,
    "penalty":    7.0,
    "red_card":   6.0,
    "var":        4.0,
    "save":       3.0,
    "near_miss":  2.0,
}

# Порог ContentDetector: чем ниже — тем больше сцен (чувствительнее)
SCENE_THRESHOLD = 10.0

# Минимальная и максимальная длина сцены для отбора (сек)
SCENE_MIN_SEC = 3.0
SCENE_MAX_SEC = 30.0   # = MAX_CLIP_DURATION_SEC из config


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class SceneInfo:
    """Одна сцена из PySceneDetect."""
    index: int
    start_sec: float
    end_sec: float

    @property
    def duration(self) -> float:
        return self.end_sec - self.start_sec


@dataclass
class ScoredMoment:
    """Сцена с событием и итоговым весом."""
    scene: SceneInfo
    event_type: str            # "goal", "penalty", … или "scene" если без событий
    event_label: str           # человекочитаемый ярлык для оверлея
    whisper_text: str          # реплика комментатора в этот момент
    score: float
    overlay_hint: str = ""     # напр. "⚡ Гол", "🔴 Удаление"


# ---------------------------------------------------------------------------
# Detector
# ---------------------------------------------------------------------------

class Detector:
    """
    Основной класс: принимает Path к raw-хайлайту,
    возвращает список ScoredMoment (топ-N по score).
    """

    def __init__(self, scene_threshold: float = SCENE_THRESHOLD) -> None:
        self._threshold = scene_threshold

    def _get_whisper(self):
        """Возвращает singleton WhisperModel из subtitles.py."""
        return _get_whisper_model()

    # ------------------------------------------------------------------
    # Публичный метод
    # ------------------------------------------------------------------

    def detect(
        self,
        video_path: Path,
        top_n: int = 4,
        language: str = "ru",
    ) -> list[ScoredMoment]:
        """
        Полный цикл: сцены → транскрипт → scoring → топ-N.

        video_path: Path к скачанному .mp4
        top_n:      сколько моментов взять (≤ MAX_TOTAL_CLIPS)
        language:   язык для Whisper и keyword match
        """
        scenes = self._detect_scenes(video_path)
        if not scenes:
            logger.warning("No scenes detected in %s", video_path)
            return []

        transcript = self._transcribe(video_path, language)
        moments = self._score_scenes(scenes, transcript, language)

        # сортируем по score DESC, берём топ-N
        moments.sort(key=lambda m: m.score, reverse=True)
        selected = moments[:top_n]

        # возвращаем в хронологическом порядке (для монтажа)
        selected.sort(key=lambda m: m.scene.start_sec)

        logger.info(
            "Detector: %d scenes → %d moments selected from %s",
            len(scenes), len(selected), video_path.name,
        )
        return selected

    # ------------------------------------------------------------------
    # Сцены
    # ------------------------------------------------------------------

    def _detect_scenes(self, video_path: Path) -> list[SceneInfo]:
        try:
            video = open_video(str(video_path))
            manager = SceneManager()
            manager.add_detector(ContentDetector(threshold=self._threshold))
            manager.detect_scenes(video, show_progress=False)
            raw = manager.get_scene_list()
        except Exception as exc:
            logger.error("PySceneDetect failed on %s: %s", video_path, exc)
            return []

        scenes: list[SceneInfo] = []
        for i, (start, end) in enumerate(raw):
            s = start.get_seconds()
            e = end.get_seconds()
            dur = e - s
            if SCENE_MIN_SEC <= dur <= SCENE_MAX_SEC:
                scenes.append(SceneInfo(index=i, start_sec=s, end_sec=e))

        logger.debug("Detected %d valid scenes (of %d total)", len(scenes), len(raw))
        return scenes

    # ------------------------------------------------------------------
    # Транскрипт
    # ------------------------------------------------------------------

    def _transcribe(
        self, video_path: Path, language: str
    ) -> list[dict]:
        """
        Возвращает список сегментов: [{start, end, text}, ...].
        Использует singleton модель из subtitles.py.
        """
        model = self._get_whisper()
        try:
            segments, _ = model.transcribe(
                str(video_path),
                language=language if language != "auto" else None,
                beam_size=1,
                word_timestamps=False,
                vad_filter=True,
            )
            result = [
                {"start": seg.start, "end": seg.end, "text": seg.text.strip()}
                for seg in segments
            ]
            logger.debug("Transcribed %d segments from %s", len(result), video_path.name)
            return result
        except Exception as exc:
            logger.error("Whisper transcription failed: %s", exc)
            return []

    # ------------------------------------------------------------------
    # Scoring
    # ------------------------------------------------------------------

    def _score_scenes(
        self,
        scenes: list[SceneInfo],
        transcript: list[dict],
        language: str,
    ) -> list[ScoredMoment]:
        moments: list[ScoredMoment] = []

        for scene in scenes:
            # реплики комментатора в окне [start-1s, end+1s]
            window_text = " ".join(
                seg["text"]
                for seg in transcript
                if seg["end"] >= scene.start_sec - 1.0
                and seg["start"] <= scene.end_sec + 1.0
            ).lower()

            event_type, event_score = self._match_event(window_text, language)
            base_score = event_score

            # небольшой бонус за хронометраж близкий к MAX_CLIP_DURATION_SEC/2
            optimal = SCENE_MAX_SEC / 2
            duration_bonus = 1.0 - abs(scene.duration - optimal) / optimal
            total_score = base_score + max(0.0, duration_bonus * 0.5)

            label, overlay = _event_label(event_type)

            moments.append(ScoredMoment(
                scene=scene,
                event_type=event_type,
                event_label=label,
                whisper_text=window_text[:200],
                score=total_score,
                overlay_hint=overlay,
            ))

        return moments

    def _match_event(
        self, text: str, language: str
    ) -> tuple[str, float]:
        """
        Ищет ключевые слова в тексте транскрипта.
        Возвращает (event_type, priority_score). "scene" если ничего не найдено.
        """
        best_event = "scene"
        best_score = 0.5  # базовый score для любой сцены

        for event, lang_map in EVENT_KEYWORDS.items():
            kws: list[str] = []
            # берём слова для конкретного языка + универсальные "all"
            kws.extend(lang_map.get(language, []))
            kws.extend(lang_map.get("all", []))
            # всегда проверяем английский как lingua franca комментаторов
            if language != "en":
                kws.extend(lang_map.get("en", []))

            if any(kw.lower() in text for kw in kws):
                priority = EVENT_PRIORITY.get(event, 1.0)
                if priority > best_score:
                    best_event = event
                    best_score = priority

        return best_event, best_score


# ---------------------------------------------------------------------------
# Хелперы
# ---------------------------------------------------------------------------

def _event_label(event_type: str) -> tuple[str, str]:
    """(human label, overlay emoji-hint)"""
    mapping = {
        "goal":      ("Гол",              "⚡ Гол"),
        "penalty":   ("Пенальти",         "🎯 Пенальти"),
        "red_card":  ("Удаление",         "🔴 Удаление"),
        "var":       ("VAR",              "🔍 VAR"),
        "save":      ("Сейв",            "🧤 Сейв"),
        "near_miss": ("Момент у ворот",   "💨 Момент"),
        "scene":     ("Ключевой момент",  "🎬 Момент"),
    }
    return mapping.get(event_type, ("Момент", "🎬 Момент"))
