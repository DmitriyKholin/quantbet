"""
QuantBet Clips — детектор v2 с vision-анализом (Фаза Clips v2).

Расширение оригинального detector.py:
  1. PySceneDetect → сцены (как раньше)
  2. faster-whisper → транскрипт (как раньше)
  3. **НОВОЕ**: vision_analyzer → описание содержимого кадра
  4. Scoring с учётом визуальной уверенности

Обратная совместимость: если vision недоступен (нет ключа API),
работает в режиме detector.py (только whisper).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from scenedetect import open_video, SceneManager
from scenedetect.detectors import ContentDetector

from src.services.video.subtitles import _get_model as _get_whisper_model
from src.services.video.clips.vision_analyzer import analyze_moment_visual, VisualAnalysis
from src.services.video.clips.detector import (
    SceneInfo, ScoredMoment, SCENE_THRESHOLD, SCENE_MIN_SEC, SCENE_MAX_SEC,
    EVENT_PRIORITY, _event_label,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Детектор v2
# ---------------------------------------------------------------------------

class DetectorV2:
    """
    Детектор с поддержкой vision-анализа.
    Если vision недоступен — фолбэк на whisper-only (как в detector.py).
    """
    
    def __init__(
        self,
        scene_threshold: float = 10.0,
        enable_vision: bool = True,
    ):
        self._threshold = scene_threshold
        self._enable_vision = enable_vision
    
    def _get_whisper(self):
        return _get_whisper_model()
    
    # ------------------------------------------------------------------
    # Публичный метод
    # ------------------------------------------------------------------
    
    def detect(
        self,
        video_path: Path,
        home_team: str,
        away_team: str,
        top_n: int = 4,
        language: str = "ru",
    ) -> list[ScoredMoment]:
        """
        Полный цикл: сцены → транскрипт → vision → scoring → топ-N.
        
        Args:
            video_path: путь к видео
            home_team: команда хозяев (для vision контекста)
            away_team: команда гостей
            top_n: сколько моментов взять
            language: язык для Whisper
        """
        scenes = self._detect_scenes(video_path)
        if not scenes:
            logger.warning("No scenes detected in %s", video_path)
            return []
        
        transcript = self._transcribe(video_path, language)
        
        # Vision анализ (если включён)
        vision_results: dict[int, Optional[VisualAnalysis]] = {}
        if self._enable_vision:
            work_dir = video_path.parent / "vision_work"
            work_dir.mkdir(exist_ok=True)
            
            logger.info("Running vision analysis for %d scenes...", len(scenes))
            for i, scene in enumerate(scenes):
                moment_dir = work_dir / f"scene_{i}"
                whisper_text = self._get_scene_text(scene, transcript)
                
                vision = analyze_moment_visual(
                    str(video_path),
                    scene.start_sec,
                    scene.end_sec,
                    home_team,
                    away_team,
                    whisper_text,
                    moment_dir,
                )
                vision_results[i] = vision
        
        # Scoring с учётом vision
        moments = self._score_scenes(scenes, transcript, vision_results, language)
        
        # Сортируем по score DESC, берём топ-N
        moments.sort(key=lambda m: m.score, reverse=True)
        selected = moments[:top_n]
        
        # Возвращаем в хронологическом порядке
        selected.sort(key=lambda m: m.scene.start_sec)
        
        logger.info(
            "DetectorV2: %d scenes → %d moments selected (vision: %s)",
            len(scenes), len(selected), "ON" if self._enable_vision else "OFF"
        )
        return selected
    
    # ------------------------------------------------------------------
    # Сцены (без изменений)
    # ------------------------------------------------------------------
    
    def _detect_scenes(self, video_path: Path) -> list[SceneInfo]:
        try:
            video = open_video(str(video_path))
            manager = SceneManager()
            manager.add_detector(ContentDetector(threshold=self._threshold))
            manager.detect_scenes(video, show_progress=False)
            raw = manager.get_scene_list()
        except Exception as exc:
            logger.error("PySceneDetect failed: %s", exc)
            return []
        
        scenes: list[SceneInfo] = []
        for i, (start, end) in enumerate(raw):
            s = start.get_seconds()
            e = end.get_seconds()
            dur = e - s
            if SCENE_MIN_SEC <= dur <= SCENE_MAX_SEC:
                scenes.append(SceneInfo(index=i, start_sec=s, end_sec=e))
        
        logger.debug("Detected %d valid scenes", len(scenes))

        # Fallback: если не нашли сцены, делим на равные сегменты
        if not scenes:
            logger.warning("No scenes from PySceneDetect, using fallback segmentation")
            duration = self._get_duration(video_path)
            segment_len = 10.0  # 10 секунд на сегмент
            
            i = 0
            t = 0.0
            while t + segment_len <= duration:
                scenes.append(SceneInfo(
                    index=i,
                    start_sec=t,
                    end_sec=min(t + segment_len, duration)
                ))
                t += segment_len
                i += 1
            
            logger.info("Created %d fallback segments", len(scenes))

        return scenes
    
    # ------------------------------------------------------------------
    # Транскрипт (без изменений)
    # ------------------------------------------------------------------
    

    def _get_duration(self, video_path: Path) -> float:
        """Получает длительность видео через ffprobe."""
        import subprocess
        try:
            result = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)],
                capture_output=True, text=True, timeout=30
            )
            return float(result.stdout.strip() or 0.0)
        except Exception:
            return 0.0
    
    def _transcribe(self, video_path: Path, language: str) -> list[dict]:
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
            logger.debug("Transcribed %d segments", len(result))
            return result
        except Exception as exc:
            logger.error("Whisper failed: %s", exc)
            return []
    
    def _get_scene_text(self, scene: SceneInfo, transcript: list[dict]) -> str:
        """Извлекает текст из транскрипта для окна сцены."""
        window_text = " ".join(
            seg["text"]
            for seg in transcript
            if seg["end"] >= scene.start_sec - 1.0
            and seg["start"] <= scene.end_sec + 1.0
        )
        return window_text[:300]  # ограничиваем длину
    
    # ------------------------------------------------------------------
    # Scoring с vision
    # ------------------------------------------------------------------
    
    def _score_scenes(
        self,
        scenes: list[SceneInfo],
        transcript: list[dict],
        vision_results: dict[int, Optional[VisualAnalysis]],
        language: str,
    ) -> list[ScoredMoment]:
        moments: list[ScoredMoment] = []
        
        for i, scene in enumerate(scenes):
            whisper_text = self._get_scene_text(scene, transcript)
            vision = vision_results.get(i)
            
            if vision and vision.confidence > 0.5:
                # Vision доступен и уверен — используем его event_type
                event_type = vision.event_type
                event_score = EVENT_PRIORITY.get(event_type, 1.0)
                description = vision.description
                overlay = vision.key_elements[0] if vision.key_elements else event_type
                
                # Бонус за высокую уверенность vision
                if vision.confidence > 0.8:
                    event_score += 0.5
                
            else:
                # Фолбэк на whisper-only (оригинальная логика)
                event_type, event_score = self._match_event_whisper(whisper_text, language)
                description = whisper_text[:100]
                overlay = event_type
            
            label, overlay_hint = _event_label(event_type)
            
            # Финальный score
            base_score = event_score
            duration_bonus = self._duration_bonus(scene.duration)
            total_score = base_score + duration_bonus
            
            moments.append(ScoredMoment(
                scene=scene,
                event_type=event_type,
                event_label=label,
                whisper_text=whisper_text,
                score=total_score,
                overlay_hint=overlay_hint,
            ))
        
        return moments
    
    def _match_event_whisper(self, text: str, language: str) -> tuple[str, float]:
        """Фолбэк: keyword-детектор на основе whisper (из detector.py)."""
        from src.services.video.clips.detector import EVENT_KEYWORDS
        
        best_event = "scene"
        best_score = 0.5
        text_lower = text.lower()
        
        for event, lang_map in EVENT_KEYWORDS.items():
            kws: list[str] = []
            kws.extend(lang_map.get(language, []))
            kws.extend(lang_map.get("all", []))
            if language != "en":
                kws.extend(lang_map.get("en", []))
            
            if any(kw.lower() in text_lower for kw in kws):
                priority = EVENT_PRIORITY.get(event, 1.0)
                if priority > best_score:
                    best_event = event
                    best_score = priority
        
        return best_event, best_score
    
    def _duration_bonus(self, duration: float) -> float:
        """Бонус за оптимальную длительность сцены."""
        optimal = SCENE_MAX_SEC / 2
        return max(0.0, (1.0 - abs(duration - optimal) / optimal) * 0.3)
