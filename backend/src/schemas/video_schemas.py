"""
Pydantic-схемы видео-фабрики (Фаза 11: единый контракт).

ГЛАВНОЕ ИЗМЕНЕНИЕ СМЫСЛА:
  `format` теперь = ТЕМАТИКА ролика (top3/facts/results/reaction/quote),
  ключ из services/video/formats.py. Раньше в API это было 'reel'
  (соотношение сторон), из-за чего get_format('reel') давал KeyError и
  быстрое создание падало. Вертикаль 9:16 — константа проекта, из
  контракта убрана: выбирать там нечего.

Из формы создания убрано ВСЁ техническое: тема, ID скрипта, ID матча,
source_ref, голос. Остаются два осмысленных выбора: тематика и стиль,
оба допускают None = «выбери случайно».
"""
from pydantic import BaseModel, Field
from typing import Optional, Literal
from datetime import datetime


# =====================================================================
# Каталог для UI (чтобы фронт не хардкодил списки)
# =====================================================================
class FormatOption(BaseModel):
    key: str
    title: str
    description: str
    uses_db_numbers: bool
    target_duration_sec: int


class StyleOption(BaseModel):
    key: str
    title: str
    bg: str
    primary: str
    accent: str


class VideoCatalog(BaseModel):
    formats: list[FormatOption]
    styles: list[StyleOption]


# =====================================================================
# Создание ролика (ручной режим)
# =====================================================================
class QuickJobRequest(BaseModel):
    """Ручное создание: только тематика и стиль. None = случайно.

    Тема, скрипт, голос, музыка, хук, длительность — подбираются
    автоматически (движок вариативности + наши данные из БД).
    """
    format: Optional[str] = Field(None, description="Ключ тематики; None = случайная")
    style: Optional[str] = Field(None, description="Ключ стиля; None = случайный")


# =====================================================================
# Джобы
# =====================================================================
class VideoRenderJobOut(BaseModel):
    id: int
    status: str
    progress: int
    format: str
    format_title: Optional[str] = None
    topic: Optional[str] = None
    source_ref: Optional[str] = None
    style: Optional[str] = None
    style_title: Optional[str] = None
    voice: Optional[str] = None
    music_on: bool
    match_id: Optional[int] = None
    generated_script_id: Optional[int] = None
    output_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    media_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration_sec: Optional[float] = None
    error_message: Optional[str] = None
    review_status: str
    reviewed_at: Optional[datetime] = None
    auto_approve: bool = False
    target_platforms: Optional[list[str]] = None
    publish_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class VideoRenderJobListItem(BaseModel):
    id: int
    status: str
    progress: int = 0
    format: str
    format_title: Optional[str] = None
    style: Optional[str] = None
    style_title: Optional[str] = None
    topic: Optional[str] = None
    review_status: str
    error_message: Optional[str] = None
    source_ref: Optional[str] = None
    created_at: datetime
    thumbnail_url: Optional[str] = None
    # Сводка публикаций для бейджей в ленте: {'instagram':'done','youtube':'pending'}
    publish_state: dict[str, str] = {}

    class Config:
        from_attributes = True


class VideoRenderJobList(BaseModel):
    items: list[VideoRenderJobListItem]
    total: int
    limit: int = 20
    offset: int = 0


class VideoReviewIn(BaseModel):
    note: Optional[str] = None


class VideoPublishJobOut(BaseModel):
    id: int
    video_render_job_id: int
    platform: str
    status: str
    dry_run: bool
    attempts: int
    title: Optional[str] = None
    caption: Optional[str] = None
    media_url: Optional[str] = None
    external_id: Optional[str] = None
    external_url: Optional[str] = None
    error_message: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PublishRequest(BaseModel):
    """Публикация готового ролика.

    when='now'  — уходит ближайшим тиком поллера (до 5 мин).
    when='slot' — ставится в ближайшее окно PUBLISH_SLOTS (защита от
                  ночного постинга и залпа, который платформы читают как спам).
    """
    platforms: list[str] = ["instagram", "youtube"]
    when: Literal["now", "slot"] = "now"
    dry_run: Optional[bool] = None  # None = взять settings.PUBLISH_DRY_RUN


# =====================================================================
# Автопилот
# =====================================================================
class AutopilotSlotOut(BaseModel):
    id: int
    enabled: bool
    slot_time: str
    tz: str
    platforms: list[str]
    lead_time_min: int
    last_launched_date: Optional[str] = None

    class Config:
        from_attributes = True


class AutopilotSlotUpdate(BaseModel):
    enabled: Optional[bool] = None
    slot_time: Optional[str] = Field(None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    platforms: Optional[list[str]] = None
    lead_time_min: Optional[int] = Field(None, ge=15, le=600)


class AutopilotStateOut(BaseModel):
    """Состояние автопилота целиком. enabled = включён хоть один слот."""
    enabled: bool
    dry_run: bool
    slots: list[AutopilotSlotOut]


class AutopilotToggleIn(BaseModel):
    enabled: bool


class SystemAlertOut(BaseModel):
    id: int
    severity: str
    category: str
    title: str
    message: Optional[str] = None
    related_job_id: Optional[int] = None
    related_publish_id: Optional[int] = None
    created_at: datetime

    class Config:
        from_attributes = True


# =====================================================================
# Клипы-хайлайты (Фаза Clips)
# =====================================================================
class ClipsJobCreate(BaseModel):
    match_id: int
    mode: Literal["recent", "historical"] = "recent"
    auto_approve: bool = False
    platforms: list[str] = ["instagram", "youtube"]

class ClipsJobOut(BaseModel):
    id: int
    mode: str
    match_id: Optional[int] = None
    home_team: Optional[str] = None
    away_team: Optional[str] = None
    league_code: Optional[str] = None
    league_name: Optional[str] = None
    match_date: Optional[datetime] = None
    home_score: Optional[int] = None
    away_score: Optional[int] = None
    status: str
    step: Optional[str] = None
    progress: int = 0
    attempts: int = 0
    error_message: Optional[str] = None
    source_title: Optional[str] = None
    source_url: Optional[str] = None
    source_channel_id: Optional[str] = None
    source_official: bool = False
    output_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    media_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    duration_sec: Optional[float] = None
    render_job_id: Optional[int] = None
    auto_approve: bool = False
    target_platforms: Optional[list[str]] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class ClipsJobList(BaseModel):
    items: list[ClipsJobOut]
    total: int
    limit: int = 20
    offset: int = 0

class ClipMatchOption(BaseModel):
    match_id: int
    home_team: str
    away_team: str
    match_date: datetime
    league_code: Optional[str] = None
    league_name: Optional[str] = None
    home_score: Optional[int] = None
    away_score: Optional[int] = None
