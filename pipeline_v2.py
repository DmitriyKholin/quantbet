"""
QuantBet Clips — оркестратор v2 с vision-анализом (Фаза Clips v2).

Конвейер:
  search   → поиск хайлайта (multi-source: YouTube/Vimeo/Dailymotion/direct)
  download → загрузка через multi_source.py
  detect   → PySceneDetect + Whisper + **Vision LLM**
  script   → генерация сценария через LLM (script_generator.py)
  select   → отбор топ-N моментов (scorer.py)
  compose  → сборка с TTS озвучкой сценария
  bridge   → создание VideoRenderJob

Обратная совместимость: если vision недоступен (нет OPENROUTER_API_KEY),
работает в fallback-режиме (whisper-only, шаблонный сценарий).
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from src.config import MAX_CLIP_DURATION_SEC, MAX_TOTAL_CLIPS
from src.db.models import ClipsJob, VideoRenderJob
from src.utils.time_utils import utc_now
from src.services.video.compose import _run_ffmpeg

from .detector_v2 import DetectorV2
from .script_generator import generate_clips_script, generate_fallback_script
from .scorer import Scorer, MatchAnalytics, load_match_analytics
from .compose_clips import ClipsComposer
from .cleanup import cleanup_after_compose, cleanup_after_bridge
from .multi_source import detect_source, download_from_source

logger = logging.getLogger(__name__)

STEPS = ["search", "download", "detect", "script", "select", "compose", "bridge"]
_ALIAS = {"overlay": "compose"}
_MAX_ATTEMPTS = 3
_CLIPS_BASE = "uploads/videos/clips"

# Проверяем доступность vision API
_VISION_AVAILABLE = bool(os.getenv("OPENROUTER_API_KEY"))

# ---------------------------------------------------------------------------
# Вспомогательные функции (без изменений из pipeline.py)
# ---------------------------------------------------------------------------

def _clips_path(*parts: str) -> str:
    return os.path.join(_CLIPS_BASE, *parts)

def _state_dir(job_id: int) -> str:
    return _clips_path("state", str(job_id))

def _probe_duration(path: str) -> float:
    import subprocess
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", path],
            capture_output=True, text=True, timeout=60,
        )
        return float(r.stdout.strip() or 0.0)
    except Exception:
        return 0.0

def _build_match_info(job: ClipsJob):
    from .downloader import MatchInfo
    return MatchInfo(
        match_id=job.match_id or 0,
        home_team=job.home_team or "",
        away_team=job.away_team or "",
        league_code=job.league_code or "",
        match_date=(job.match_date.strftime("%Y-%m-%d") if job.match_date else ""),
    )

def _snapshot_analytics(job: ClipsJob) -> MatchAnalytics:
    an = job.analytics or {}
    return MatchAnalytics(
        match_id=job.match_id or 0,
        home_team=job.home_team or "—",
        away_team=job.away_team or "—",
        league_code=job.league_code or "",
        league_name=job.league_name or "",
        match_date=(job.match_date.isoformat() if job.match_date else "1970-01-01"),
        prob_1=float(an.get("prob_1") or 0),
        prob_x=float(an.get("prob_x") or 0),
        prob_2=float(an.get("prob_2") or 0),
        home_xg=float(an.get("home_xg") or 0),
        away_xg=float(an.get("away_xg") or 0),
        home_score=job.home_score,
        away_score=job.away_score,
    )

# ---------------------------------------------------------------------------
# Шаги конвейера
# ---------------------------------------------------------------------------

def _step_search(job: ClipsJob, db: Session) -> None:
    """
    Поиск хайлайта (multi-source).
    Сохраняет URL и тип источника в job.
    """
    # Если есть прямая ссылка в video_sources — используем её
    if job.video_sources and isinstance(job.video_sources, dict):
        for platform in ["youtube", "vimeo", "dailymotion", "direct"]:
            if url := job.video_sources.get(platform):
                job.source_url = url
                job.source_type = detect_source(url)
                db.commit()
                logger.info("Using direct video source: %s (%s)", url, job.source_type)
                return
    
    # Иначе — поиск через downloader (оригинальная логика)
    from .downloader import search_highlights
    
    match_info = _build_match_info(job)
    cand = search_highlights(match_info, mode=job.mode)
    
    if cand is None:
        raise RuntimeError("Не найден подходящий хайлайт")
    
    job.source_url = cand.url
    job.source_channel_id = getattr(cand, "channel_id", None)
    job.source_title = getattr(cand, "title", None)
    job.source_duration_sec = float(getattr(cand, "duration", 0) or 0)
    job.source_official = bool(getattr(cand, "is_official", False))
    job.source_type = "youtube"  # search_highlights возвращает только YouTube
    db.commit()

def _step_download(job: ClipsJob, db: Session) -> None:
    """Скачивание из multi-source."""
    if not job.source_url:
        raise RuntimeError("нет source_url (пропущен search)")
    
    source_type = detect_source(job.source_url)
    path = download_from_source(job.source_url, source_type, job.match_id or 0)
    
    if path is None:
        raise RuntimeError(f"Скачивание не удалось: {source_type}")
    
    job.raw_path = str(path)
    db.commit()

def _step_detect(job: ClipsJob, db: Session) -> None:
    """Detect: PySceneDetect + Whisper + Vision (если включён) или целиком для коротких."""
    
    raw = Path(job.raw_path)
    if not raw.exists():
        raise ValueError(f"Raw video not found: {raw}")
    
    # Проверяем длительность
    import subprocess
    try:
        dur_result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(raw)],
            capture_output=True, text=True, timeout=30
        )
        duration = float(dur_result.stdout.strip() or 0.0)
    except Exception:
        duration = 0.0
    
    # Если видео < 5 минут — это хайлайт, нужен плотный vision-анализ
    if 0 < duration < 300:
        logger.info(
            "[CLIPS-V2] %s: Highlight video (%.1fs), running dense vision analysis",
            job.id, duration
        )
        
        # SCENE VISION: детектим сцены (PySceneDetect), потом vision на каждой
        from scenedetect import open_video, SceneManager
        from scenedetect.detectors import ContentDetector
        from src.services.video.clips.vision_analyzer import analyze_moment_visual
        
        # 1. PySceneDetect (быстро, бесплатно)
        logger.info("[CLIPS-V2] %s: Running PySceneDetect on highlight", job.id)
        try:
            video = open_video(str(job.raw_path))
            manager = SceneManager()
            manager.add_detector(ContentDetector(threshold=10.0))
            manager.detect_scenes(video, show_progress=False)
            raw_scenes = manager.get_scene_list()
        except Exception as exc:
            logger.error("PySceneDetect failed: %s, fallback to segments", exc)
            # Fallback: делим на равные 15-сек сегменты
            raw_scenes = []
            t = 0.0
            while t < duration:
                from scenedetect import FrameTimecode
                start = FrameTimecode(timecode=t, fps=30)
                end = FrameTimecode(timecode=min(t + 15.0, duration), fps=30)
                raw_scenes.append((start, end))
                t += 15.0
        
        logger.info("[CLIPS-V2] %s: Detected %d scenes, running vision", job.id, len(raw_scenes))
        
        # 2. Vision анализ на каждой сцене
        work_dir = Path(job.raw_path).parent / "vision_work"
        work_dir.mkdir(exist_ok=True)
        
        vision_segments = []
        for i, (start, end) in enumerate(raw_scenes):
            t_start = start.get_seconds()
            t_end = end.get_seconds()
            
            scene_dir = work_dir / f"scene_{i}"
            
            vision = analyze_moment_visual(
                str(job.raw_path),
                t_start,
                t_end,
                job.home_team or "Команда 1",
                job.away_team or "Команда 2",
                whisper_text="",
                work_dir=scene_dir,
            )
            
            if vision and vision.confidence > 0.5:
                vision_segments.append({
                    "time": t_start,
                    "duration": t_end - t_start,
                    "event_type": vision.event_type,
                    "description": vision.description,
                    "confidence": vision.confidence,
                    "key_elements": vision.key_elements,
                })
                logger.info(
                    "[CLIPS-V2] %s: Scene %d (%.1f-%.1fs) → %s (%.2f): %s",
                    job.id, i, t_start, t_end, vision.event_type, 
                    vision.confidence, vision.description[:60]
                )
        
        logger.info(

        # FALLBACK: если vision не дал результатов, делаем равномерную нарезку
        if not vision_segments:
            logger.warning(
                "[CLIPS-V2] %s: Vision analysis produced no results, using timed fallback",
                job.id
            )
            t = 0.0
            while t < duration:
                vision_segments.append({
                    "time": t,
                    "duration": min(15.0, duration - t),
                    "event_type": "action",
                    "description": f"Эпизод матча ({int(t//60)}:{int(t%60):02d}-{int((t+15)//60)}:{int((t+15)%60):02d})",
                    "confidence": 0.6,
                    "key_elements": ["⚽ Игровой момент"],
                })
                t += 15.0

        # FALLBACK: если vision не дал результатов
        if not vision_segments:
            logger.warning(
                "[CLIPS-V2] %s: Vision analysis produced no results, using timed fallback",
                job.id
            )
            t = 0.0
            while t < duration:
                vision_segments.append({
                    "time": t,
                    "duration": min(15.0, duration - t),
                    "event_type": "action",
                    "description": f"Эпизод матча ({int(t//60)}:{int(t%60):02d}-{int((t+15)//60)}:{int((t+15)%60):02d})",
                    "confidence": 0.6,
                    "key_elements": ["⚽ Игровой момент"],
                })
                t += 15.0
            "[CLIPS-V2] %s: Vision complete, %d/%d scenes analyzed",
            job.id, len(vision_segments), len(raw_scenes)
        )

        # FALLBACK: если vision не дал результатов, делаем равномерную нарезку
        if not vision_segments:
            logger.warning(
                "[CLIPS-V2] %s: Vision analysis produced no results, using timed fallback",
                job.id
            )
            t = 0.0
            while t < duration:
                vision_segments.append({
                    "time": t,
                    "duration": min(15.0, duration - t),
                    "event_type": "action",
                    "description": f"Эпизод матча ({int(t//60)}:{int(t%60):02d}-{int((t+15)//60)}:{int((t+15)%60):02d})",
                    "confidence": 0.6,
                    "key_elements": ["⚽ Игровой момент"],
                })
                t += 15.0
        
        # Сохраняем результаты vision для script generator
        job.scenes = {
            "video_duration": duration,
            "is_full_highlight": True,
            "vision_segments": vision_segments,  # временная шкала событий
            "moments": [{
                "scene": {"index": 0, "start_sec": 0.0, "end_sec": duration},
                "event_type": "highlight_full",
                "event_label": "Официальные хайлайты",
                "whisper_text": "",
                "score": 10.0,
                "overlay_hint": "⚽ Хайлайты матча",
            }]
        }
        
        # Идём на script (генерация комментария по vision_segments)
        job.step = "script"
        job.progress = 50
        db.commit()
        return
    
    # Иначе — стандартный detect
    """Детекция с vision-анализом."""
    if not job.raw_path:
        raise RuntimeError("нет raw_path (пропущен download)")
    
    detector = DetectorV2(enable_vision=_VISION_AVAILABLE)
    
    moments = detector.detect(
        Path(job.raw_path),
        home_team=job.home_team or "Команда 1",
        away_team=job.away_team or "Команда 2",
        top_n=MAX_TOTAL_CLIPS,
        language="ru",
    )
    
    if not moments:
        raise RuntimeError("Detector не нашёл моментов")
    
    # Сохраняем моменты с vision-анализом
    job.scenes = {
        "video_duration": _probe_duration(job.raw_path),
        "vision_enabled": _VISION_AVAILABLE,
        "moments": [
            {
                "scene": {
                    "index": m.scene.index,
                    "start_sec": m.scene.start_sec,
                    "end_sec": m.scene.end_sec,
                },
                "event_type": m.event_type,
                "event_label": m.event_label,
                "whisper_text": m.whisper_text,
                "score": m.score,
                "overlay_hint": m.overlay_hint,
            }
            for m in moments
        ],
    }
    db.commit()

def _step_script(job: ClipsJob, db: Session) -> None:
    """
    Генерация сценария через LLM.
    Для хайлайтов с vision_segments создаёт комментарий по временной шкале.
    """
    if not job.scenes:
        raise RuntimeError("нет scenes (пропущен detect)")
    
    # Путь 1: Хайлайт с плотным vision-анализом
    if job.scenes.get("is_full_highlight") and "vision_segments" in job.scenes:
        logger.info(
            "[CLIPS-V2] %s: Generating commentary from %d vision segments",
            job.id, len(job.scenes["vision_segments"])
        )
        
        # Преобразуем vision_segments в формат для script_generator
        from .vision_analyzer import VisualAnalysis
        
        moments_for_script = []
        for seg in job.scenes["vision_segments"]:
            vision = VisualAnalysis(
                event_type=seg["event_type"],
                description=seg["description"],
                confidence=seg["confidence"],
                key_elements=seg.get("key_elements", []),
                humor_hook=None,  # плотный анализ не генерирует юмор
            )
            # whisper_text пуст (для хайлайтов используем только vision)
            moments_for_script.append((vision, ""))
        
        analytics = _snapshot_analytics(job)
        
        # Генерируем временную озвучку через LLM
        if _VISION_AVAILABLE:
            scenes = generate_clips_script(analytics, moments_for_script)
        else:
            logger.warning("Vision API unavailable, using fallback")
            scenes = generate_fallback_script(analytics, moments_for_script)
        
        if not scenes:
            raise RuntimeError("Script generation failed for highlight")
        
        # Сохраняем сценарий с временными метками
        # Привязываем каждую сцену к ближайшему vision_segment
        script_with_timing = []
        seg_times = [s["time"] for s in job.scenes["vision_segments"]]
        
        for scene in scenes:
            # Для intro/cta таймкод = начало/конец видео
            if scene["type"] == "intro":
                scene["video_time"] = 0.0
            elif scene["type"] == "cta":
                scene["video_time"] = job.scenes["video_duration"] - 5.0
            else:
                # Для moment берём следующий непривязанный segment
                # (простая эвристика — можно улучшить)
                idx = len([s for s in script_with_timing if s["type"] == "moment"])
                if idx < len(seg_times):
                    scene["video_time"] = seg_times[idx]
                else:
                    scene["video_time"] = seg_times[-1] if seg_times else 0.0
            
            script_with_timing.append(scene)
        
        job.generated_script = {
            "scenes": script_with_timing,
            "is_timeline": True,  # флаг для composer
        }
        db.commit()
        return
    
    # Путь 2: Обычный ролик (старая логика с момента-клипами)
    from .detector import ScoredMoment, SceneInfo
    moments = []
    for p in job.scenes["moments"]:
        sc = p["scene"]
        scene = SceneInfo(index=sc["index"], start_sec=sc["start_sec"], end_sec=sc["end_sec"])
        moment = ScoredMoment(
            scene=scene,
            event_type=p["event_type"],
            event_label=p["event_label"],
            whisper_text=p["whisper_text"],
            score=p["score"],
            overlay_hint=p["overlay_hint"],
        )
        moments.append(moment)
    
    analytics = _snapshot_analytics(job)
    
    # Создаём заглушки VisualAnalysis из имеющихся данных
    from .vision_analyzer import VisualAnalysis
    moments_for_script = []
    for m in moments:
        vision = VisualAnalysis(
            event_type=m.event_type,
            description=m.event_label,
            confidence=0.7,
            key_elements=[m.overlay_hint],
            humor_hook=None,
        )
        moments_for_script.append((vision, m.whisper_text))
    
    if _VISION_AVAILABLE:
        scenes = generate_clips_script(analytics, moments_for_script)
    else:
        logger.warning("Vision API unavailable, using fallback")
        scenes = generate_fallback_script(analytics, moments_for_script)
    
    if not scenes:
        raise RuntimeError("Script generation failed")
    
    job.generated_script = {
        "scenes": scenes,
        "is_timeline": False,
    }
    db.commit()


def _step_select(job: ClipsJob, db: Session) -> None:
    """Отбор и нарезка клипов."""
    if not job.scenes:
        raise RuntimeError("нет scenes")
    
    # Если это полный хайлайт — пропускаем scorer, не нарезаем
    if job.scenes.get("is_full_highlight"):
        logger.info("[CLIPS-V2] %s: Full highlight, skipping scorer/cutting", job.id)
        
        # Копируем raw_path без нарезки
        work = _state_dir(job.id)
        Path(work).mkdir(parents=True, exist_ok=True)
        
        import shutil
        full_clip_path = os.path.join(work, "clip_0.mp4")
        shutil.copy2(job.raw_path, full_clip_path)
        
        # Создаём selected с единственным "клипом" (весь хайлайт)
        moment_data = job.scenes["moments"][0]
        job.selected = {
            "video_duration": job.scenes["video_duration"],
            "is_full_highlight": True,
            "moments": [{
                "scene": moment_data["scene"],
                "event_type": moment_data["event_type"],
                "event_label": moment_data["event_label"],
                "whisper_text": "",
                "score": 10.0,
                "overlay_hint": moment_data["overlay_hint"],
                "cut_path": full_clip_path,
            }]
        }
        db.commit()
        return
    
    from .detector import ScoredMoment, SceneInfo
    moments = []
    for p in job.scenes["moments"]:
        sc = p["scene"]
        scene = SceneInfo(index=sc["index"], start_sec=sc["start_sec"], end_sec=sc["end_sec"])
        moment = ScoredMoment(
            scene=scene,
            event_type=p["event_type"],
            event_label=p["event_label"],
            whisper_text=p["whisper_text"],
            score=p["score"],
            overlay_hint=p["overlay_hint"],
        )
        moments.append(moment)
    
    video_duration = float(job.scenes.get("video_duration", 540.0))
    scorer = Scorer()
    # Для хайлайтов разрешаем длинные клипы (до 180 сек)
    # Определяем хайлайты по длительности (<5 минут)
    is_highlight = (
        job.source_duration_sec and 
        job.source_duration_sec < 300
    )
    # Для коротких хайлайтов разрешаем полную длительность (до 300 сек)
    max_dur = 300 if is_highlight else MAX_CLIP_DURATION_SEC
    
    selected = scorer.select(
        moments,
        video_duration=video_duration,
        top_n=MAX_TOTAL_CLIPS,
        max_clip_duration_sec=max_dur,
    )
    
    if not selected:
        raise RuntimeError("Scorer не отобрал моментов")
    
    # Режем клипы
    from .pipeline import _cut_clip
    raw = job.raw_path
    work = _state_dir(job.id)
    Path(work).mkdir(parents=True, exist_ok=True)
    
    clips = []
    for i, m in enumerate(selected):
        cut_path = os.path.join(work, f"clip_{i}.mp4")
        _cut_clip(raw, m.scene.start_sec, m.scene.end_sec, cut_path)
        clips.append({
            "scene": {"index": m.scene.index, "start_sec": m.scene.start_sec, "end_sec": m.scene.end_sec},
            "event_type": m.event_type,
            "event_label": m.event_label,
            "whisper_text": m.whisper_text,
            "score": m.score,
            "overlay_hint": m.overlay_hint,
            "cut_path": cut_path,
        })
    
    job.selected = {"video_duration": video_duration, "moments": clips}
    db.commit()

def _step_compose(job: ClipsJob, db: Session) -> None:
    """Сборка с озвучкой."""
    if not job.selected or not job.generated_script:
        raise RuntimeError("нет selected/script")
    
    out_dir = os.path.join(_CLIPS_BASE, "rendered")
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    out_path = os.path.join(out_dir, f"clip_{job.id}.mp4")
    
    composer = ClipsComposer(voice="energetic")
    
    # Путь 1: Timeline-режим для хайлайтов
    if job.generated_script.get("is_timeline"):
        logger.info("[CLIPS-V2] %s: Timeline composition mode", job.id)
        
        analytics = _snapshot_analytics(job)
        
        final = composer.compose_timeline(
            analytics=analytics,
            full_video_path=job.raw_path,
            script_scenes=job.generated_script["scenes"],
            out_path=out_path,
            work_dir=_state_dir(job.id),
        )
    
    # Путь 2: Обычная композиция (нарезанные клипы)
    else:
        logger.info("[CLIPS-V2] %s: Standard clips composition", job.id)
        
        from .detector import ScoredMoment, SceneInfo
        moments_with_clips = []
        for p in job.selected["moments"]:
            sc = p["scene"]
            scene = SceneInfo(index=sc["index"], start_sec=sc["start_sec"], end_sec=sc["end_sec"])
            moment = ScoredMoment(
                scene=scene,
                event_type=p["event_type"],
                event_label=p["event_label"],
                whisper_text=p["whisper_text"],
                score=p["score"],
                overlay_hint=p["overlay_hint"],
            )
            moments_with_clips.append((moment, p["cut_path"]))
        
        analytics = _snapshot_analytics(job)
        
        final = composer.compose_with_script(
            analytics=analytics,
            moments_with_clips=moments_with_clips,
            script_scenes=job.generated_script["scenes"],
            out_path=out_path,
            work_dir=_state_dir(job.id),
        )
    
    job.output_path = final
    job.duration_sec = _probe_duration(final)
    
    # Thumbnail
    thumb_path = os.path.join(out_dir, f"clip_{job.id}_thumb.jpg")
    _run_ffmpeg(
        ["ffmpeg", "-y", "-ss", "1.0", "-i", final,
         "-frames:v", "1", "-vf", "scale=720:1280", "-q:v", "3", thumb_path],
        timeout=60, what="clip_thumbnail",
    )
    job.thumbnail_path = thumb_path
    db.commit()
    cleanup_after_compose(job)


def _step_bridge(job: ClipsJob, db: Session) -> None:
    """Создание VideoRenderJob (без изменений)."""
    if not job.output_path:
        raise RuntimeError("нет output_path")
    
    auto = bool(job.auto_approve)
    rj = VideoRenderJob(
        status="done",
        progress=100,
        format="clips",
        topic=f"{job.home_team or ''} — {job.away_team or ''} | Хайлайты",
        source_ref=f"clips:{job.mode}:{job.match_id}",
        match_id=job.match_id,
        output_path=job.output_path,
        thumbnail_path=job.thumbnail_path,
        review_status="approved" if auto else "pending_review",
        reviewed_at=utc_now() if auto else None,
        auto_approve=auto,
        target_platforms=job.target_platforms,
        music_on=True,
    )
    db.add(rj)
    db.flush()
    job.render_job_id = rj.id
    db.commit()
    cleanup_after_bridge(job)

# ---------------------------------------------------------------------------
# Точка входа
# ---------------------------------------------------------------------------

def process_clips_job_v2(job_id: int, *, db: Session, from_step: Optional[str] = None) -> dict:
    """
    Обработка ClipsJob с новым конвейером (vision + script generation).
    
    Обратная совместимость: если vision недоступен — работает без него.
    """
    job = db.get(ClipsJob, job_id)
    if job is None:
        raise ValueError(f"ClipsJob {job_id} не найден")
    
    if from_step:
        step = _ALIAS.get(from_step, from_step)
        if step not in STEPS:
            raise ValueError(f"Неизвестный шаг '{from_step}'")
        job.status = "running"
        job.step = step
        db.commit()
    else:
        if job.status == "done":
            return {"job_id": job.id, "final_status": "done", "skipped": True}
        if job.status == "failed" and job.attempts >= _MAX_ATTEMPTS:
            return {"job_id": job.id, "final_status": "failed", "error": "max attempts"}
        job.status = "running"
        job.step = None
        job.progress = 0
        job.attempts += 1
        db.commit()
    
    start_idx = STEPS.index(job.step) if job.step in STEPS else 0
    executed: list[str] = []
    
    try:
        for i in range(start_idx, len(STEPS)):
            step_name = STEPS[i]
            job.step = step_name
            job.progress = int((i / len(STEPS)) * 90) + 5
            db.commit()
            
            fn = {
                "search": _step_search,
                "download": _step_download,
                "detect": _step_detect,
                "script": _step_script,  # НОВЫЙ ШАГ
                "select": _step_select,
                "compose": _step_compose,
                "bridge": _step_bridge,
            }[step_name]
            fn(job, db)
            executed.append(step_name)
            logger.info("[CLIPS-V2] %s: шаг '%s' ок", job.id, step_name)
        
        job.status = "done"
        job.step = "bridge"
        job.progress = 100
        job.error_message = None
        db.commit()
        
        logger.info(
            "[CLIPS-V2] %s: готово (vision: %s), render_job=%s",
            job.id, "ON" if _VISION_AVAILABLE else "OFF", job.render_job_id
        )
        return {
            "job_id": job.id,
            "final_status": "done",
            "render_job_id": job.render_job_id,
            "steps": executed,
            "vision_enabled": _VISION_AVAILABLE,
        }
    
    except Exception as e:
        db.rollback()
        job.status = "failed"
        job.error_message = str(e)[:2000]
        db.commit()
        logger.exception("[CLIPS-V2] %s: упал на шаге %s: %s", job.id, job.step, e)
        return {
            "job_id": job.id,
            "final_status": "failed",
            "step": job.step,
            "error": str(e)[:2000],
        }
