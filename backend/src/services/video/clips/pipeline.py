"""
QuantBet Clips — оркестратор (Step 9).

Конвейер: search -> download -> detect -> select -> compose -> bridge.

  search   ищет хайлайт официального канала (downloader.search_highlights)
  download качает наружу из хайлайта (downloader.download)
  detect   PySceneDetect + faster-whisper -> моменты (detector.Detector)
  select   веса + лимиты -> топ-N (scorer.Scorer), здесь же режем клипы
  compose  масштаб 9:16 + watermark + TTS-аналитика + CTA (compose_clips)
  bridge   создаёт VideoRenderJob(format='clips', status='done')
           -> дальше ШТАТНАЯ публикация (publish_job_service) без правок

compose.py / tts.py / subtitles.py / music.py / youtube.py / instagram.py
НЕ ТРОГАЕМ — только импортируем через существующие модули.

КАЖДЫЙ шаг коммитится в БД: перезапуск/краш не теряет прогресс, а
render_clip --from-step может стартовать с любого шага.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from src.config import MAX_CLIP_DURATION_SEC, MAX_TOTAL_CLIPS, MAX_TOTAL_RAW_SEC
from src.db.models import ClipsJob, VideoRenderJob
from src.utils.time_utils import utc_now
from src.services.video.compose import _run_ffmpeg

logger = logging.getLogger(__name__)

# Полный список шагов (порядок важен). 'overlay' — псевдоним 'compose':
# watermark/оверлей жжётся внутри compose_clips, отдельного шага нет.
STEPS = ["search", "download", "detect", "select", "compose", "bridge"]
_ALIAS = {"overlay": "compose"}
_MAX_ATTEMPTS = 3

# Ресурсные лимиты: не душим соседние проекты.
_THREADS = ["-threads", "2"]
_CLIPS_BASE = "uploads/videos/clips"


# ---------------------------------------------------------------------------
# Вспомогательные
# ---------------------------------------------------------------------------
def _clips_path(*parts: str) -> str:
    return os.path.join(_CLIPS_BASE, *parts)


def _state_dir(job_id: int) -> str:
    return _clips_path("state", str(job_id))


def _probe_duration(path: str) -> float:
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", path],
            capture_output=True, text=True, timeout=60,
        )
        return float(r.stdout.strip() or 0.0)
    except Exception:
        return 0.0


def _reconstruct_moment(payload: dict, job_id: int):
    """ScoredMoment из снимка в ClipsJob.selected."""
    from src.services.video.clips.detector import ScoredMoment, SceneInfo
    sc = payload.get("scene", {})
    scene = SceneInfo(index=sc.get("index", 0), start_sec=sc.get("start_sec", 0),
                      end_sec=sc.get("end_sec", 0))
    return ScoredMoment(
        scene=scene,
        event_type=payload.get("event_type", "scene"),
        event_label=payload.get("event_label", ""),
        whisper_text=payload.get("whisper_text", ""),
        score=payload.get("score", 0.0),
        overlay_hint=payload.get("overlay_hint", payload.get("event_label", "")),
    )


def _cut_clip(raw_path: str, start_sec: float, end_sec: float, out_path: str) -> str:
    """Режет момент из raw-хайлайта, сохраняя оригинальный звук стадиона
    (нужен _mix_audio в compose_clips)."""
    cmd = [
        "ffmpeg", "-y", "-ss", f"{start_sec:.3f}", "-i", raw_path,
        "-t", f"{end_sec - start_sec:.3f}",
        *_THREADS,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        out_path,
    ]
    _run_ffmpeg(cmd, timeout=120, what=f"cut_clip_{int(start_sec)}")
    return out_path


def _snapshot_analytics(job: ClipsJob):
    """MatchAnalytics из снимка ClipsJob (не из latest_predictions.json —
    для исторического матча тот файл давно перезаписан)."""
    from src.services.video.clips.scorer import MatchAnalytics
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
        prob_2=float(an.get("prob_2", 0)),
        home_xg=float(an.get("home_xg") or 0),
        away_xg=float(an.get("away_xg") or 0),
        home_score=job.home_score,
        away_score=job.away_score,
    )


def _build_match_info(job: ClipsJob):
    from src.services.video.clips.downloader import MatchInfo
    return MatchInfo(
        match_id=job.match_id or 0,
        home_team=job.home_team or "",
        away_team=job.away_team or "",
        league_code=job.league_code or "",
        match_date=(job.match_date.strftime("%Y-%m-%d") if job.match_date else ""),
    )


def create_clips_job(db: Session, match_id: int, mode: str = "recent",
                     auto_approve: bool = False,
                     platforms: Optional[list[str]] = None) -> ClipsJob:
    """Создаёт ClipsJob со снимком аналитики (используется CLI и API-путь)."""
    from src.db.models import Match, League, Team
    from src.services.video.clips.scorer import load_match_analytics

    match = db.get(Match, match_id)
    if match is None:
        raise ValueError(f"Матч {match_id} не найден")
    an = load_match_analytics(match.id)
    # Аналитика необязательна — клип собирается и без неё, TTS-блок просто пропускается
    analytics_available = an is not None

    home = db.get(Team, match.home_team_id)
    away = db.get(Team, match.away_team_id)
    lg = db.get(League, match.league_id)

    job = ClipsJob(
        mode=mode,
        match_id=match.id,
        home_team=home.name if home else "—",
        away_team=away.name if away else "—",
        league_code=lg.code if lg else None,
        league_name=lg.name if lg else None,
        match_date=match.date,
        home_score=match.home_score,
        away_score=match.away_score,
        analytics={
            "prob_1": an.prob_1 if analytics_available else None,
            "prob_x": an.prob_x if analytics_available else None,
            "prob_2": an.prob_2 if analytics_available else None,
            "home_xg": an.home_xg if analytics_available else None,
            "away_xg": an.away_xg if analytics_available else None,
            "analytics_available": analytics_available,
        },
        status="pending",
        step=None,
        progress=0,
        auto_approve=auto_approve,
        target_platforms=platforms or ["instagram", "youtube"],
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


# ---------------------------------------------------------------------------
# Шаги
# ---------------------------------------------------------------------------
def _step_search(job: ClipsJob, db: Session) -> None:
    from src.services.video.clips.downloader import search_highlights

    cand = search_highlights(_build_match_info(job), mode=job.mode)
    if cand is None:
        raise RuntimeError("Не найден подходящий хайлайт (нет официального канала / стоп-лист)")
    job.source_url = cand.url
    job.source_channel_id = cand.channel_id
    job.source_title = cand.title
    job.source_duration_sec = float(getattr(cand, "duration", 0) or 0)
    job.source_official = bool(getattr(cand, "is_official", False))
    db.commit()


def _step_download(job: ClipsJob, db: Session) -> None:
    from src.services.video.clips.downloader import download

    candidate = None
    # candidate нужно восстановить минимально: download требует VideoCandidate.
    from src.services.video.clips.downloader import VideoCandidate
    candidate = VideoCandidate(
        url=job.source_url or "",
        title=job.source_title or "",
        channel_id=job.source_channel_id or "",
        channel="",
        duration=job.source_duration_sec or 0,
        upload_date="",
        is_official=job.source_official,
        view_count=0,
        score=0,
    )
    path = download(candidate, job.match_id or 0)
    if path is None:
        raise RuntimeError("Скачивание хайлайта не удалось")
    job.raw_path = str(path)
    db.commit()


def _step_detect(job: ClipsJob, db: Session) -> None:
    from src.services.video.clips.detector import Detector

    if not job.raw_path:
        raise RuntimeError("нет raw_path (пропущен download)")
    d = Detector()
    moments = d.detect(Path(job.raw_path), top_n=MAX_TOTAL_CLIPS, language="ru")
    if not moments:
        raise RuntimeError("Detector не нашёл сцен с событиями")
    job.scenes = {
        "video_duration": _probe_duration(job.raw_path),
        "moments": [
            {
                "scene": {"index": m.scene.index,
                          "start_sec": m.scene.start_sec,
                          "end_sec": m.scene.end_sec},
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


def _step_select(job: ClipsJob, db: Session) -> None:
    from src.services.video.clips.scorer import Scorer

    if not job.scenes:
        raise RuntimeError("нет scenes (пропущен detect)")
    moments = [_reconstruct_moment(p, job.id) for p in job.scenes["moments"]]
    video_duration = float(job.scenes.get("video_duration") or job.source_duration_sec or 540.0)

    sel = Scorer().select(moments, video_duration=video_duration, top_n=MAX_TOTAL_CLIPS)
    if not sel:
        raise RuntimeError("Scorer не отобрал ни одного момента (все длиннее лимита?)")

    # Режем каждый момент -> клипы для compose (сохраняем звук стадиона).
    raw = job.raw_path
    work = _state_dir(job.id)
    Path(work).mkdir(parents=True, exist_ok=True)

    clips = []
    for i, m in enumerate(sel):
        cut_path = os.path.join(work, f"clip_{i}.mp4")
        _cut_clip(raw, m.scene.start_sec, m.scene.end_sec, cut_path)
        clips.append({
            "scene": {"index": m.scene.index,
                      "start_sec": m.scene.start_sec,
                      "end_sec": m.scene.end_sec},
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
    from src.services.video.clips.scorer import Scorer  # noqa: F401
    from src.services.video.clips.compose_clips import ClipsComposer

    if not job.selected:
        raise RuntimeError("нет selected (пропущен select)")
    analytics = _snapshot_analytics(job)
    moments_payload = job.selected["moments"]

    # Восстанавливаем ScoredMoment + пару (moment, cut_path) для composer.
    moments_with_clips = []
    for p in moments_payload:
        m = _reconstruct_moment(p, job.id)
        moments_with_clips.append((m, p["cut_path"]))

    out_dir = os.path.join(_CLIPS_BASE, "rendered")
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    out_path = os.path.join(out_dir, f"clip_{job.id}.mp4")

    composer = ClipsComposer()
    final = composer.compose(
        analytics=analytics,
        moments_with_clips=moments_with_clips,
        out_path=out_path,
        work_dir=_state_dir(job.id),
    )
    job.output_path = final
    job.duration_sec = _probe_duration(final)

    # Превью-кадр для ленты.
    thumb_path = os.path.join(out_dir, f"clip_{job.id}_thumb.jpg")
    _run_ffmpeg(
        ["ffmpeg", "-y", "-ss", "1.0", "-i", final,
         "-frames:v", "1", "-vf", "scale=720:1280", "-q:v", "3", thumb_path],
        timeout=60, what="clip_thumbnail",
    )
    job.thumbnail_path = thumb_path
    db.commit()


def _step_bridge(job: ClipsJob, db: Session) -> None:
    """Создаёт VideoRenderJob(format='clips', status='done') -> штатная публикация."""
    if not job.output_path:
        raise RuntimeError("нет output_path (пропущен compose)")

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
        duration_sec=job.duration_sec,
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


# ---------------------------------------------------------------------------
# Точка входа (вызывается из scheduler.job_poll_clips_queue)
# ---------------------------------------------------------------------------
def process_clips_job(job_id: int, *, db: Session,
                      from_step: Optional[str] = None) -> dict:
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
            return {"job_id": job.id, "final_status": "failed",
                    "error": "исчерпаны попытки"}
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
                "select": _step_select,
                "compose": _step_compose,
                "bridge": _step_bridge,
            }[step_name]
            fn(job, db)
            executed.append(step_name)
            logger.info("[CLIPS] %s: шаг '%s' ок", job.id, step_name)

        job.status = "done"
        job.step = "bridge"
        job.progress = 100
        job.error_message = None
        db.commit()
        logger.info("[CLIPS] %s: готово, render_job=%s", job.id, job.render_job_id)
        return {"job_id": job.id, "final_status": "done",
                "render_job_id": job.render_job_id, "steps": executed}

    except Exception as e:
        db.rollback()
        job.status = "failed"
        job.error_message = str(e)[:2000]
        db.commit()
        logger.exception("[CLIPS] %s: упал на шаге %s: %s", job.id, job.step, e)
        return {"job_id": job.id, "final_status": "failed",
                "step": job.step, "error": str(e)[:2000]}
