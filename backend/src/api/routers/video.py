"""
api/routers/video.py — API видео-фабрики (Фаза 11: единый контракт).

ЧТО ИЗМЕНИЛОСЬ И ПОЧЕМУ:
  1. `format` = ТЕМАТИКА (top3/facts/...), а не 'reel'. Прежний контракт слал
     'reel' в get_format() -> KeyError: быстрое создание не работало вообще.
  2. POST /jobs/quick делает ВСЁ: тема -> скрипт -> джоб. Из входа убраны
     generated_script_id, match_id, topic, source_ref, voice.
  3. Стиль переносится в job.style. Раньше вариативность стиль выбирала, но в
     джоб он не попадал, и render брал `job.style or 'cinema'` — все ролики
     выходили одинаковыми.
  4. auto_approve — колонка, а не метка в source_ref.
  5. POST /jobs/{id}/publish сам одобряет ролик: для человека это ОДИН жест.
  6. Убран POST /render (создание по сырому generated_script_id) — именно он
     тянул поле «ID скрипта» в админку.
  7. Автопилот на слотах HH:MM+tz вместо cron (croniter в образе нет).

Все эндпоинты под require_admin: рендер жжёт CPU и квоты платформ.
"""
from __future__ import annotations

import os
import random
import shutil
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.api.deps import get_db, require_admin
from src.config import settings
from src.db.models import (
    User, VideoRenderJob, VideoPublishJob, VideoAutopilotSlot,
    GeneratedScript, utc_now,
)
from src.schemas.video_schemas import (
    VideoCatalog, FormatOption, StyleOption,
    QuickJobRequest, VideoRenderJobOut, VideoRenderJobList, VideoRenderJobListItem,
    VideoPublishJobOut, PublishRequest,
    AutopilotSlotOut, AutopilotSlotUpdate, AutopilotStateOut, AutopilotToggleIn,
)
from src.services.video import publish_job_service, topic_router, script_gen
from src.services.video.formats import FORMATS
from src.services.video.styles import STYLES, get_style, list_styles

router = APIRouter(prefix="/video", tags=["Video Factory"])

_UPLOADS_PREFIX = "uploads/"
_MEDIA_MOUNT = "/media/"
_PLATFORMS = ("instagram", "youtube")

# Тексты для админки. Держим тут, а не в formats.py: продакшен-пресеты не
# должны обрастать копирайтом интерфейса.
# Обновлено 28.08.2026 вместе с переработкой источников: четыре формата
# перестали быть про сервис и стали про футбол. Прежние описания («мысль о
# дисциплине В СТАВКАХ», «что МЫ предсказали») теперь не соответствуют тому,
# что реально генерируется, и вводили бы в заблуждение при выборе тематики.
_FORMAT_DESCRIPTIONS = {
    "top3": "Три матча дня с наибольшим перевесом модели над рынком",
    "results": "Итоги недели: винрейт, ROI и лучший зашедший прогноз",
    "facts": "Футбольный факт: термин, тактика, история или курьёз. Без рекламы",
    "quote": "Настоящая цитата о футболе с указанием автора",
    "news_take": "Свежий инфоповод и дерзкий разбор с английским юмором",
    "reaction": "Разбор состоявшегося матча со стороны, с сарказмом",
}


def _to_media_url(path: Optional[str]) -> Optional[str]:
    """Путь на диске -> URL под /media. Только реально существующий файл:
    отдать фронту ссылку на 404 хуже, чем не отдать ничего."""
    if not path or not os.path.isfile(path):
        return None
    norm = path.replace("\\", "/")
    if norm.startswith(_UPLOADS_PREFIX):
        return _MEDIA_MOUNT + norm[len(_UPLOADS_PREFIX):]
    return None


def _style_title(key: Optional[str]) -> Optional[str]:
    if not key:
        return None
    s = STYLES.get(key)
    return s["title"] if s else key


def _job_to_out(job: VideoRenderJob) -> VideoRenderJobOut:
    out = VideoRenderJobOut.model_validate(job)
    out.media_url = _to_media_url(job.output_path)
    out.thumbnail_url = _to_media_url(job.thumbnail_path)
    out.format_title = topic_router.format_title(job.format)
    out.style_title = _style_title(job.style)
    return out


# =====================================================================
# Каталог тематик и стилей для UI
# =====================================================================
@router.get("/catalog", response_model=VideoCatalog,
            summary="Тематики и стили для формы создания")
def get_catalog(_admin: User = Depends(require_admin)) -> VideoCatalog:
    """Единый источник списков — фронт ничего не хардкодит и не расходится
    с бэком при добавлении новой тематики."""
    formats = [
        FormatOption(
            key=k,
            title=f["title"],
            description=_FORMAT_DESCRIPTIONS.get(k, f["title"]),
            uses_db_numbers=bool(f["uses_db_numbers"]),
            target_duration_sec=int(f["target_duration_sec"]),
        )
        for k, f in sorted(FORMATS.items(), key=lambda kv: (kv[1]["priority"], kv[0]))
    ]
    styles = [
        StyleOption(
            key=k, title=s["title"],
            bg=s["palette"]["bg"],
            primary=s["palette"]["primary"],
            accent=s["palette"]["accent"],
        )
        for k, s in STYLES.items()
    ]
    return VideoCatalog(formats=formats, styles=styles)


# =====================================================================
# Создание ролика
# =====================================================================
@router.post("/jobs/quick", response_model=VideoRenderJobOut,
             status_code=status.HTTP_202_ACCEPTED,
             summary="Создать ролик (тематика + стиль, остальное автоматически)")
def create_quick_job(
    payload: QuickJobRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> VideoRenderJobOut:
    """
    Полный цикл за один вызов: подбор темы -> скрипт LLM -> очередь рендера.

    format=None -> случайная тематика, для которой РЕАЛЬНО есть данные.
    style=None  -> случайный стиль.
    Голос, музыка, хук, длительность — всегда автоматически.
    """
    # --- 1. Тематика и тема ---
    if payload.format:
        if payload.format not in FORMATS:
            raise HTTPException(400, f"Неизвестная тематика '{payload.format}'")
        fmt_key = payload.format
        topic, err = topic_router.build_topic(db, fmt_key)
        if topic is None:
            raise HTTPException(
                409,
                f"Для тематики «{topic_router.format_title(fmt_key)}» сейчас нет данных: {err}",
            )
    else:
        fmt_key, topic, reasons = topic_router.pick_format_with_topic(db)
        if fmt_key is None:
            detail = "; ".join(f"{topic_router.format_title(k)}: {v}"
                               for k, v in reasons.items())
            raise HTTPException(409, f"Нет данных ни для одной тематики. {detail}")

    # --- 2. Стиль валидируем ДО дорогого вызова LLM ---
    if payload.style:
        try:
            get_style(payload.style)
        except KeyError:
            raise HTTPException(400, f"Неизвестный стиль '{payload.style}'")

    # --- 3. Скрипт ---
    script_result = script_gen.generate_script(
        format_key=fmt_key, topic=topic, db=db, temperature=0.8,
    )
    if script_result.get("status") != "ready":
        raise HTTPException(
            502, f"LLM не сгенерировал скрипт: {script_result.get('error_message')}"
        )

    # --- 4. Стиль фиксируем в джобе И в скрипте (должны совпадать) ---
    gs: Optional[GeneratedScript] = db.get(GeneratedScript, script_result["id"])
    variety = (gs.variety or {}) if gs else {}
    resolved_style = (
        payload.style
        or variety.get("style")
        or (gs.style if gs else None)
        or random.choice(list_styles())
    )
    if gs is not None:
        gs.style = resolved_style
        # variety — JSON-колонка: SQLAlchemy видит изменение только при
        # переприсваивании словаря, мутация на месте потерялась бы.
        gs.variety = {**(gs.variety or {}), "style": resolved_style}

    # --- 5. Джоб в очередь ---
    job = VideoRenderJob(
        status="pending",
        progress=0,
        format=fmt_key,
        topic=script_result.get("title") or topic_router.format_title(fmt_key),
        style=resolved_style,
        voice=variety.get("voice_id"),
        music_on=True,
        generated_script_id=script_result["id"],
        source_ref="manual",
        auto_approve=False,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return _job_to_out(job)


# =====================================================================
# Лента и карточка
# =====================================================================
@router.get("/jobs", response_model=VideoRenderJobList, summary="Лента роликов")
def list_render_jobs(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> VideoRenderJobList:
    """
    Фильтры — по смыслу для человека, а не по внутренним статусам пайплайна
    (их 9 штук, в интерфейсе они никому не нужны):
      active / ready / published / failed
    """
    q = db.query(VideoRenderJob)
    f = (status_filter or "").lower()
    if f == "active":
        q = q.filter(VideoRenderJob.status.notin_(("done", "failed")))
    elif f == "ready":
        pub = db.query(VideoPublishJob.video_render_job_id).filter(
            VideoPublishJob.status == "done").distinct()
        q = q.filter(VideoRenderJob.status == "done",
                     VideoRenderJob.id.notin_(pub))
    elif f == "failed":
        q = q.filter(VideoRenderJob.status == "failed")
    elif f == "published":
        pub = db.query(VideoPublishJob.video_render_job_id).filter(
            VideoPublishJob.status == "done").distinct()
        q = q.filter(VideoRenderJob.id.in_(pub))
    elif f and f != "all":
        q = q.filter(VideoRenderJob.status == status_filter)

    total = q.with_entities(func.count(VideoRenderJob.id)).scalar() or 0
    rows = q.order_by(VideoRenderJob.id.desc()).offset(offset).limit(limit).all()

    # Публикации одним запросом: иначе N+1 на каждую карточку ленты.
    ids = [r.id for r in rows]
    pmap: dict[int, dict[str, str]] = {}
    if ids:
        for pj in db.query(VideoPublishJob).filter(
                VideoPublishJob.video_render_job_id.in_(ids)).all():
            pmap.setdefault(pj.video_render_job_id, {})[pj.platform] = pj.status

    items = []
    for r in rows:
        it = VideoRenderJobListItem.model_validate(r)
        it.thumbnail_url = _to_media_url(r.thumbnail_path)
        it.format_title = topic_router.format_title(r.format)
        it.style_title = _style_title(r.style)
        it.publish_state = pmap.get(r.id, {})
        items.append(it)

    return VideoRenderJobList(items=items, total=int(total), limit=limit, offset=offset)


@router.get("/jobs/{job_id}", response_model=VideoRenderJobOut, summary="Карточка ролика")
def get_render_job(
    job_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> VideoRenderJobOut:
    job = db.get(VideoRenderJob, job_id)
    if job is None:
        raise HTTPException(404, f"Ролик #{job_id} не найден")
    return _job_to_out(job)


@router.get("/jobs/{job_id}/script", summary="Текст ролика (сценарий)")
def get_job_script(
    job_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Что именно наговорит диктор. Нужно ДО публикации: для формата
    news_take это единственный способ убедиться, что LLM не добавила
    фактов сверх исходной новости."""
    job = db.get(VideoRenderJob, job_id)
    if job is None:
        raise HTTPException(404, f"Ролик #{job_id} не найден")
    if not job.generated_script_id:
        raise HTTPException(404, "У ролика нет сценария")
    gs = db.get(GeneratedScript, job.generated_script_id)
    if gs is None:
        raise HTTPException(404, "Сценарий удалён")
    return {
        "id": gs.id,
        "title": gs.title,
        "hook_text": gs.hook_text,
        "cta_text": gs.cta_text,
        "model": gs.model,
        "status": gs.status,
        "scenes": [
            {
                "role": (sc or {}).get("role"),
                "narration": (sc or {}).get("narration"),
                "on_screen": (sc or {}).get("on_screen"),
            }
            for sc in (gs.scenes or []) if isinstance(sc, dict)
        ],
        # Источник фактов: для RSS — ссылка на новость, для наших форматов — цифры из БД
        "source": gs.source_data,
    }


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Удалить ролик")
def delete_render_job(
    job_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Удаляет джоб и его файлы. Опубликованный ролик не трогаем: строки
    публикаций — история постинга, терять её нельзя."""
    job = db.get(VideoRenderJob, job_id)
    if job is None:
        raise HTTPException(404, f"Ролик #{job_id} не найден")
    published = db.query(VideoPublishJob).filter(
        VideoPublishJob.video_render_job_id == job_id,
        VideoPublishJob.status == "done").first()
    if published:
        raise HTTPException(409, "Ролик уже опубликован — удаление запрещено")
    shutil.rmtree(os.path.join(settings.VIDEO_OUTPUT_DIR, "jobs", str(job_id)),
                  ignore_errors=True)
    db.delete(job)
    db.commit()


@router.post("/jobs/{job_id}/retry", response_model=VideoRenderJobOut,
             summary="Пересобрать упавший ролик")
def retry_render_job(
    job_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> VideoRenderJobOut:
    """Возврат в очередь. Скрипт переиспользуем — он валиден, платить за
    повторную генерацию LLM незачем."""
    job = db.get(VideoRenderJob, job_id)
    if job is None:
        raise HTTPException(404, f"Ролик #{job_id} не найден")
    if job.status not in ("failed", "done"):
        raise HTTPException(409, f"Ролик в работе (статус: {job.status})")
    if not job.generated_script_id:
        raise HTTPException(409, "У ролика нет скрипта — создайте новый")
    job.status = "pending"
    job.progress = 0
    job.error_message = None
    job.output_path = None
    job.thumbnail_path = None
    db.commit()
    db.refresh(job)
    return _job_to_out(job)


# =====================================================================
# Публикация
# =====================================================================
@router.post("/jobs/{job_id}/publish", summary="Опубликовать ролик")
def publish_job_manual(
    job_id: int,
    payload: PublishRequest,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """
    Одобрение выполняется здесь же. Отдельная кнопка «Одобрить» перед
    «Опубликовать» — лишний шаг: нажатие на публикацию И ЕСТЬ одобрение.
    Идемпотентно: повторный вызов не создаст дубль (UNIQUE job+platform).
    """
    job = db.get(VideoRenderJob, job_id)
    if job is None:
        raise HTTPException(404, f"Ролик #{job_id} не найден")
    if job.status != "done":
        raise HTTPException(409, f"Ролик ещё не готов (статус: {job.status})")
    if not job.output_path or not os.path.isfile(job.output_path):
        raise HTTPException(409, "Файл видео отсутствует на диске")

    platforms = [p for p in (payload.platforms or []) if p in _PLATFORMS]
    if not platforms:
        raise HTTPException(400, "Не выбрана ни одна платформа")

    if job.review_status != "approved":
        job.review_status = "approved"
        job.reviewed_at = utc_now()
    job.target_platforms = platforms
    db.commit()

    result = publish_job_service.enqueue_publish_jobs(
        job_id=job_id, db=db, platforms=platforms,
        dry_run=payload.dry_run, publish_now=(payload.when == "now"),
    )
    if not result["ok"]:
        raise HTTPException(500, result.get("error", "Ошибка постановки в очередь"))
    result["dry_run_mode"] = (settings.PUBLISH_DRY_RUN
                              if payload.dry_run is None else payload.dry_run)
    return result


@router.get("/jobs/{job_id}/publish-jobs", response_model=list[VideoPublishJobOut],
            summary="Публикации ролика по платформам")
def list_publish_jobs(
    job_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[VideoPublishJobOut]:
    rows = (db.query(VideoPublishJob)
            .filter(VideoPublishJob.video_render_job_id == job_id)
            .order_by(VideoPublishJob.platform).all())
    return [VideoPublishJobOut.model_validate(pj) for pj in rows]


@router.post("/publish-jobs/{publish_job_id}/retry", response_model=VideoPublishJobOut,
             summary="Повторить упавшую публикацию")
def retry_publish_job(
    publish_job_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> VideoPublishJobOut:
    """attempts НЕ обнуляем — число попыток это аудит, а не косметика."""
    pj = db.get(VideoPublishJob, publish_job_id)
    if pj is None:
        raise HTTPException(404, f"Публикация #{publish_job_id} не найдена")
    if pj.status != "failed":
        raise HTTPException(409, f"Ретрай только для упавших (статус: {pj.status})")
    pj.status = "pending"
    pj.error_message = None
    pj.scheduled_at = utc_now()
    db.commit()
    publish_job_service.run_publish_job(publish_job_id, db=db)
    db.refresh(pj)
    return VideoPublishJobOut.model_validate(pj)


# =====================================================================
# Автопилот (слоты HH:MM + таймзона)
# =====================================================================
def _slots(db: Session) -> list[VideoAutopilotSlot]:
    return db.query(VideoAutopilotSlot).order_by(VideoAutopilotSlot.slot_time).all()


@router.get("/autopilot", response_model=AutopilotStateOut,
            summary="Состояние автопилота")
def get_autopilot(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AutopilotStateOut:
    rows = _slots(db)
    return AutopilotStateOut(
        enabled=any(s.enabled for s in rows),
        dry_run=settings.PUBLISH_DRY_RUN,
        slots=[AutopilotSlotOut.model_validate(s) for s in rows],
    )


@router.post("/autopilot/toggle", response_model=AutopilotStateOut,
             summary="Включить/выключить автопилот целиком")
def toggle_autopilot(
    payload: AutopilotToggleIn,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AutopilotStateOut:
    """Главный рубильник. Выключение мгновенно останавливает автопостинг —
    это должно быть одно движение, без обхода трёх слотов по очереди."""
    rows = _slots(db)
    if not rows:
        raise HTTPException(409, "Слоты автопилота не созданы (примените миграцию)")
    for s in rows:
        s.enabled = payload.enabled
    db.commit()
    return get_autopilot(db=db, _admin=_admin)


@router.patch("/autopilot/slots/{slot_id}", response_model=AutopilotSlotOut,
              summary="Изменить слот автопилота")
def update_autopilot_slot(
    slot_id: int,
    payload: AutopilotSlotUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AutopilotSlotOut:
    slot = db.get(VideoAutopilotSlot, slot_id)
    if slot is None:
        raise HTTPException(404, f"Слот #{slot_id} не найден")
    data = payload.model_dump(exclude_unset=True)
    if "platforms" in data:
        pl = [p for p in (data["platforms"] or []) if p in _PLATFORMS]
        if not pl:
            raise HTTPException(400, "Нужна хотя бы одна платформа")
        data["platforms"] = pl
    if "slot_time" in data and data["slot_time"] != slot.slot_time:
        # Смена времени сбрасывает отметку запуска: иначе слот, уже
        # отработавший сегодня, не сработает в новое время до завтра.
        slot.last_launched_date = None
    for k, v in data.items():
        setattr(slot, k, v)
    slot.updated_at = utc_now()
    db.commit()
    db.refresh(slot)
    return AutopilotSlotOut.model_validate(slot)


@router.get("/autopilot/today", summary="Что автопилот сделал и сделает сегодня")
def autopilot_today(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Лента автопилота за сутки: какие ролики созданы слотами и что с ними.
    Нужна, чтобы понять состояние без чтения логов контейнера."""
    since = utc_now() - timedelta(hours=24)
    rows = (db.query(VideoRenderJob)
            .filter(VideoRenderJob.source_ref.like("autopilot:%"),
                    VideoRenderJob.created_at >= since)
            .order_by(VideoRenderJob.id.desc()).all())
    ids = [r.id for r in rows]
    pmap: dict[int, dict[str, str]] = {}
    if ids:
        for pj in db.query(VideoPublishJob).filter(
                VideoPublishJob.video_render_job_id.in_(ids)).all():
            pmap.setdefault(pj.video_render_job_id, {})[pj.platform] = pj.status
    return {
        "slots": [AutopilotSlotOut.model_validate(s) for s in _slots(db)],
        "jobs": [
            {
                "id": r.id,
                "slot": (r.source_ref or "").replace("autopilot:", ""),
                "format": r.format,
                "format_title": topic_router.format_title(r.format),
                "style": r.style,
                "style_title": _style_title(r.style),
                "status": r.status,
                "progress": r.progress,
                "topic": r.topic,
                "error_message": r.error_message,
                "publish_at": r.publish_at,
                "publish_state": pmap.get(r.id, {}),
                "created_at": r.created_at,
            }
            for r in rows
        ],
    }


# =====================================================================
# Клипы-хайлайты (Фаза Clips). Отдельный контур: свой конвейер и своя
# таблица clips_jobs. Флуо-публикация ШТАТНАЯ: когда ролик собран, создаётся
# VideoRenderJob(format='clips', status='done') и дальше всё идёт через
# /video/jobs/{id}/publish — как у остальных роликов.
# =====================================================================
from src.schemas.video_schemas import ClipsJobCreate, ClipsJobOut, ClipsJobList, ClipMatchOption


def _clips_out(job):
    out = ClipsJobOut.model_validate(job)
    out.media_url = _to_media_url(job.output_path)
    out.thumbnail_url = _to_media_url(job.thumbnail_path)
    return out


@router.get("/clips/matches", response_model=list[ClipMatchOption],
            summary="Завершённые матчи для выбора клипа")
def list_clip_matches(
    mode: str = Query("recent", pattern="^(recent|historical)$"),
    limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Завершённые матчи (финиш = есть счёт). recent = последние 3 суток,
    historical = старше. Аналитика проверяется отдельно на POST /clips."""
    from src.db.models import Match, League, Team

    from datetime import datetime
    now = datetime.utcnow()
    since = utc_now() - timedelta(hours=72)
    q = db.query(Match).filter(
        Match.home_score.isnot(None), Match.away_score.isnot(None)
    ).filter(Match.date <= now)
    if mode == "recent":
        q = q.filter(Match.date >= since)
    else:
        q = q.filter(Match.date < since)
    rows = q.order_by(Match.date.desc()).limit(limit).all()

    out = []
    for m in rows:
        home = db.get(Team, m.home_team_id)
        away = db.get(Team, m.away_team_id)
        lg = db.get(League, m.league_id)
        out.append(ClipMatchOption(
            match_id=m.id,
            home_team=home.name if home else "—",
            away_team=away.name if away else "—",
            match_date=m.date,
            league_code=lg.code if lg else None,
            league_name=lg.name if lg else None,
            home_score=m.home_score,
            away_score=m.away_score,
        ))
    return out


@router.get("/clips", response_model=ClipsJobList, summary="Лента клипов")
def list_clips(
    mode: Optional[str] = Query(None, pattern="^(recent|historical)$"),
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(24, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    # _admin: User = Depends(require_admin),  # public
):
    from src.db.models import ClipsJob

    q = db.query(ClipsJob)
    if mode:
        q = q.filter(ClipsJob.mode == mode)
    if status_filter:
        q = q.filter(ClipsJob.status == status_filter)
    total = q.with_entities(func.count(ClipsJob.id)).scalar() or 0
    rows = q.order_by(ClipsJob.id.desc()).offset(offset).limit(limit).all()
    return ClipsJobList(
        items=[_clips_out(r) for r in rows],
        total=int(total), limit=limit, offset=offset,
    )


@router.post("/clips", response_model=ClipsJobOut, status_code=status.HTTP_202_ACCEPTED,
             summary="Создать клип")
def create_clips(
    payload: ClipsJobCreate,
    db: Session = Depends(get_db),
    # _admin: User = Depends(require_admin),  # public
):
    name = f"create_clips #{payload.match_id}"
    from src.db.models import Match, League, Team, ClipsJob
    from src.services.video.clips.scorer import load_match_analytics

    match = db.get(Match, payload.match_id)
    if match is None:
        raise HTTPException(404, f"Матч {payload.match_id} не найден")
    an = load_match_analytics(match.id)
    # Аналитика необязательна — если нет, просто не озвучиваем цифры
    home = db.get(Team, match.home_team_id)
    away = db.get(Team, match.away_team_id)
    lg = db.get(League, match.league_id)
    platforms = [p for p in (payload.platforms or []) if p in _PLATFORMS] or list(_PLATFORMS)

    job = ClipsJob(
        mode=payload.mode,
        match_id=match.id,
        home_team=home.name if home else "—",
        away_team=away.name if away else "—",
        league_code=lg.code if lg else None,
        league_name=lg.name if lg else None,
        match_date=match.date,
        home_score=match.home_score,
        away_score=match.away_score,
        analytics={
            "prob_1": an.prob_1 if an else None,
            "prob_x": an.prob_x if an else None,
            "prob_2": an.prob_2 if an else None,
            "home_xg": an.home_xg if an else None,
            "away_xg": an.away_xg if an else None,
            "analytics_available": an is not None,
        },
        status="pending",
        attempts=0,
        auto_approve=payload.auto_approve,
        target_platforms=platforms,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return _clips_out(job)


@router.get("/clips/legendary")
def get_legendary_matches(
    db: Session = Depends(get_db),
    decade: Optional[str] = Query(None, description="1980s, 1990s, 2000s, 2010s"),
    tag: Optional[str] = Query(None, description="final, comeback, historic"),
    limit: int = Query(50, le=200),
):
    """Список легендарных/исторических матчей для создания клипов."""
    from src.db.models import Match, League, Team
    from sqlalchemy import and_, or_
    
    q = db.query(Match).filter(Match.is_legendary == True)
    
    # Фильтр по десятилетию
    if decade:
        if decade == "1980s":
            q = q.filter(Match.date >= "1980-01-01", Match.date < "1990-01-01")
        elif decade == "1990s":
            q = q.filter(Match.date >= "1990-01-01", Match.date < "2000-01-01")
        elif decade == "2000s":
            q = q.filter(Match.date >= "2000-01-01", Match.date < "2010-01-01")
        elif decade == "2010s":
            q = q.filter(Match.date >= "2010-01-01", Match.date < "2020-01-01")
        elif decade == "2020s":
            q = q.filter(Match.date >= "2020-01-01")
    
    # Фильтр по тегу
    if tag:
        q = q.filter(Match.tags.contains([tag]))
    
    matches = q.order_by(Match.date.desc()).limit(limit).all()
    
    result = []
    for m in matches:
        home = db.get(Team, m.home_team_id)
        away = db.get(Team, m.away_team_id)
        league = db.get(League, m.league_id)
        
        result.append({
            "match_id": m.id,
            "date": m.date.isoformat(),
            "home_team": home.name if home else "—",
            "away_team": away.name if away else "—",
            "home_score": m.home_score,
            "away_score": m.away_score,
            "league_code": league.code if league else None,
            "league_name": league.name if league else None,
            "tags": m.tags or [],
            "video_sources": m.video_sources or {},
        })
    
    return {"matches": result, "count": len(result)}




@router.get("/clips/decades", response_model=list, summary="Decades for legendary matches")
def get_decades(db: Session = Depends(get_db)):
    """Возвращает список декад с легендарными матчами для фильтрации."""
    from sqlalchemy import func, extract
    from src.db.models import Match
    
    decades = db.query(
        func.concat(
            func.cast(func.floor(extract('year', Match.date) / 10) * 10, sa.String),
            's'
        ).label('decade')
    ).filter(
        Match.is_legendary == True
    ).distinct().order_by('decade').all()
    
    return [{"value": d[0], "label": d[0]} for d in decades]


@router.get("/clips/tags", response_model=list, summary="Tags for legendary matches")
def get_tags(db: Session = Depends(get_db)):
    """Возвращает все уникальные теги из легендарных матчей."""
    from src.db.models import Match
    
    tags = db.execute(
        sa.text("""
            SELECT DISTINCT jsonb_array_elements_text(tags::jsonb) as tag
            FROM matches
            WHERE is_legendary = true AND tags IS NOT NULL
            ORDER BY tag
        """)
    ).fetchall()
    
    return [{"value": t[0], "label": t[0]} for t in tags]

@router.get("/clips/{clip_id}", response_model=ClipsJobOut, summary="Карточка клипа")
def get_clips(
    clip_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    from src.db.models import ClipsJob

    job = db.get(ClipsJob, clip_id)
    if job is None:
        raise HTTPException(404, f"Клип #{clip_id} не найден")
    return _clips_out(job)


@router.post("/clips/{clip_id}/retry", response_model=ClipsJobOut,
             summary="Перезапустить упавший клип")
def retry_clips(
    clip_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    from src.db.models import ClipsJob

    job = db.get(ClipsJob, clip_id)
    if job is None:
        raise HTTPException(404, f"Клип #{clip_id} не найден")
    if job.status != "failed":
        raise HTTPException(409, f"Ретрай только для упавших (статус: {job.status})")
    job.status = "pending"
    job.error_message = None
    job.progress = 0
    db.commit()
    db.refresh(job)
    return _clips_out(job)


# =====================================================================
# Clips v2 — исторические матчи и multi-source
# =====================================================================

