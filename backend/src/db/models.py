from datetime import datetime
from typing import Optional, List

from sqlalchemy import String, Integer, DateTime, Boolean, ForeignKey, Float, JSON, UniqueConstraint, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from sqlalchemy.dialects.postgresql import ARRAY

from src.utils.time_utils import utc_now


class Base(DeclarativeBase):
    pass


class League(Base):
    __tablename__ = "leagues"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    country: Mapped[Optional[str]] = mapped_column(String(50))
    code: Mapped[Optional[str]] = mapped_column(String(10), unique=True)

    teams: Mapped[List["Team"]] = relationship(back_populates="league")
    matches: Mapped[List["Match"]] = relationship(back_populates="league")


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    league_id: Mapped[Optional[int]] = mapped_column(ForeignKey("leagues.id"))

    league: Mapped["League"] = relationship(back_populates="teams")
    aliases: Mapped[List["TeamAlias"]] = relationship(back_populates="team", cascade="all, delete-orphan")

    __table_args__ = (UniqueConstraint('league_id', 'name', name='uq_team_name_league'),)


class TeamAlias(Base):
    __tablename__ = "team_aliases"

    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    alias: Mapped[str] = mapped_column(String(100), index=True)
    source: Mapped[Optional[str]] = mapped_column(String(50))

    team: Mapped["Team"] = relationship(back_populates="aliases")

    __table_args__ = (UniqueConstraint('alias', 'source', name='uq_team_alias_source'),)


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(50), default="football-data.org")
    external_match_id: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"))
    date: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    home_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    away_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    home_team: Mapped["Team"] = relationship(foreign_keys=[home_team_id])
    away_team: Mapped["Team"] = relationship(foreign_keys=[away_team_id])
    home_score: Mapped[Optional[int]] = mapped_column(Integer)
    away_score: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="SCHEDULED")
    meta_data: Mapped[Optional[dict]] = mapped_column(JSON)

    league: Mapped["League"] = relationship(back_populates="matches")
    odds: Mapped[List["OddsSnapshot"]] = relationship(back_populates="match")
    decisions: Mapped[List["BetDecision"]] = relationship(back_populates="match")


    # Легендарные/исторические матчи
    is_legendary: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    tags: Mapped[Optional[dict]] = mapped_column(JSON)  # ["final", "comeback", "decade_80s"]
    video_sources: Mapped[Optional[dict]] = mapped_column(JSON)  # {"youtube": "url", "vimeo": "url"}

    __table_args__ = (UniqueConstraint('source', 'external_match_id', name='uq_match_ext_id'),)


class OddsSnapshot(Base):
    __tablename__ = "odds_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"))
    bookmaker: Mapped[str] = mapped_column(String(50))
    odds_data: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    is_closing: Mapped[bool] = mapped_column(Boolean, default=False)
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)

    match: Mapped["Match"] = relationship(back_populates="odds")


class BetDecision(Base):
    __tablename__ = "bet_decisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    match_id: Mapped[int] = mapped_column(ForeignKey("matches.id"))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    bet_type: Mapped[str] = mapped_column(String(20))
    market_type: Mapped[Optional[str]] = mapped_column(String(50))
    selection_name: Mapped[Optional[str]] = mapped_column(String(50))
    raw_model_prob: Mapped[Optional[float]] = mapped_column(Float)
    calibrated_prob: Mapped[Optional[float]] = mapped_column(Float)
    market_prob: Mapped[Optional[float]] = mapped_column(Float)
    model_prob: Mapped[float] = mapped_column(Float)
    shrinkage_weight: Mapped[Optional[float]] = mapped_column(Float)
    available_odd: Mapped[float] = mapped_column(Float)
    edge_calculated: Mapped[float] = mapped_column(Float)
    llm_uncertainty: Mapped[Optional[float]] = mapped_column(Float)
    llm_reason: Mapped[Optional[str]] = mapped_column(Text)
    action: Mapped[str] = mapped_column(String(20))
    recommended_stake_pct: Mapped[float] = mapped_column(Float)
    closing_odd: Mapped[Optional[float]] = mapped_column(Float)
    clv_pct: Mapped[Optional[float]] = mapped_column(Float)
    bankroll_at_decision: Mapped[Optional[float]] = mapped_column(Float)
    calibration_version: Mapped[Optional[str]] = mapped_column(String(100))
    result_hit: Mapped[Optional[int]] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="skipped", index=True)
    stake_amount: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    placed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)
    settled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)
    pnl: Mapped[Optional[float]] = mapped_column(Float)

    match: Mapped["Match"] = relationship(back_populates="decisions")

    __table_args__ = (UniqueConstraint('match_id', 'bet_type', name='uq_bet_decision_match_type'),)


class LLMCache(Base):
    __tablename__ = "llm_cache"

    id: Mapped[int] = mapped_column(primary_key=True)
    cache_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    match_name: Mapped[str] = mapped_column(String(255))
    bet_type: Mapped[str] = mapped_column(String(50))
    response_data: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[Optional[str]] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(50), default="client")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    auth_provider: Mapped[str] = mapped_column(String(50), default="local")
    provider_user_id: Mapped[Optional[str]] = mapped_column(String(255), index=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(255))
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    subscription: Mapped[Optional["Subscription"]] = relationship(back_populates="user", uselist=False)
    payments: Mapped[List["Payment"]] = relationship(back_populates="user")


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    plan_name: Mapped[str] = mapped_column(String(50), default="free")
    active_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    user: Mapped["User"] = relationship(back_populates="subscription")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    external_payment_id: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    plan_name: Mapped[str] = mapped_column(String(50))
    amount: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(50), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    user: Mapped["User"] = relationship(back_populates="payments")


class ContactRequest(Base):
    __tablename__ = "contact_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255))
    message: Mapped[str] = mapped_column(String(2000))
    status: Mapped[str] = mapped_column(String(20), default="new")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class SeoPage(Base):
    __tablename__ = "seo_pages"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(255), index=True)
    entity_type: Mapped[str] = mapped_column(String(50), index=True)
    entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    url: Mapped[str] = mapped_column(String(500), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(String(1000))
    h1: Mapped[str] = mapped_column(String(500))
    intro: Mapped[Optional[str]] = mapped_column(Text)
    plain_explanation: Mapped[Optional[str]] = mapped_column(Text)
    faq_json: Mapped[Optional[dict]] = mapped_column(JSON)
    links_json: Mapped[Optional[dict]] = mapped_column(JSON)
    data_json: Mapped[Optional[dict]] = mapped_column(JSON)
    canonical: Mapped[Optional[str]] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(30), default="draft", index=True)
    indexable: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    seo_score: Mapped[int] = mapped_column(Integer, default=0, index=True)
    last_generated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    __table_args__ = (UniqueConstraint("entity_type", "slug", name="uq_seo_page_entity_slug"),)


class SeoGenerationLog(Base):
    __tablename__ = "seo_generation_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(String(30), default="running", index=True)
    pages_total: Mapped[int] = mapped_column(Integer, default=0)
    pages_created: Mapped[int] = mapped_column(Integer, default=0)
    pages_updated: Mapped[int] = mapped_column(Integer, default=0)
    errors_json: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)



class Breakdown(Base):
    __tablename__ = "breakdowns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    match_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("matches.id"), index=True)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content: Mapped[Optional[str]] = mapped_column(Text)
    data_json: Mapped[Optional[dict]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class VideoRenderJob(Base):
    __tablename__ = "video_render_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    format: Mapped[str] = mapped_column(String(30), nullable=False, default="reel")
    topic: Mapped[Optional[str]] = mapped_column(String(500))
    source_ref: Mapped[Optional[str]] = mapped_column(String(500))
    style: Mapped[Optional[str]] = mapped_column(String(50))
    voice: Mapped[Optional[str]] = mapped_column(String(100))
    music_on: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # match_id: FK на matches, ON DELETE SET NULL (удаление матча не убивает джоб)
    match_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("matches.id", ondelete="SET NULL"), index=True)
    # Ссылки на будущие сущности — пока без FK (таблиц ещё нет), навесим позже
    workspace_id: Mapped[Optional[int]] = mapped_column(Integer)
    generated_script_id: Mapped[Optional[int]] = mapped_column(Integer)
    media_asset_id: Mapped[Optional[int]] = mapped_column(Integer)
    # JSON-поля пайплайна (в БД это jsonb; тип JSON проекта читает/пишет dict корректно)
    scenes: Mapped[Optional[dict]] = mapped_column(JSON)
    background_paths: Mapped[Optional[dict]] = mapped_column(JSON)
    music_path: Mapped[Optional[str]] = mapped_column(String(1000))
    music_attribution: Mapped[Optional[str]] = mapped_column(String(500))
    output_path: Mapped[Optional[str]] = mapped_column(String(1000))
    subtitles_path: Mapped[Optional[str]] = mapped_column(String(1000))
    thumbnail_path: Mapped[Optional[str]] = mapped_column(String(1000))
    last_style: Mapped[Optional[str]] = mapped_column(String(50))
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    # --- Фаза 8: review-контур (полуавтомат) ---
    # pending_review -> approved | rejected. Публикуются ТОЛЬКО approved.
    review_status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending_review")
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # Проставляется только после успеха ВСЕХ платформ + grace-период
    files_cleaned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # --- Фаза 11: единый контракт создания/публикации ---
    # True -> после успешного рендера ролик одобряется автоматически.
    # Раньше это протаскивали строкой source_ref="auto_approve": смысловое
    # поле подменялось меткой, для автопостинга без ревью — недопустимо.
    auto_approve: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Куда публиковать: ['instagram','youtube']. NULL = решается при публикации.
    target_platforms: Mapped[Optional[list[str]]] = mapped_column(ARRAY(Text))
    # Желаемое время публикации (UTC). Проставляет автопилот под свой слот.
    publish_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)


class VideoPublishJob(Base):
    """Задание на публикацию: ОДНА строка = ОДНА платформа.

    Почему не колонки yt_url/ig_url в VideoRenderJob: у YouTube и Instagram
    независимые статусы, ретраи и ошибки. Правило "IG залил, YT упал ->
    файл НЕ удалять" иначе не выражается.

    UNIQUE(video_render_job_id, platform) — защита от двойного постинга.
    """
    __tablename__ = "video_publish_jobs"
    __table_args__ = (
        UniqueConstraint("video_render_job_id", "platform",
                         name="uq_video_publish_jobs_job_platform"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    video_render_job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("video_render_jobs.id", ondelete="CASCADE"), nullable=False
    )
    # 'youtube' | 'instagram'
    platform: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    # pending -> publishing -> done | failed | skipped
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", index=True)
    # True = прогон без реального обращения к API платформы
    dry_run: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Снимок того, что реально ушло на платформу (YT: title <= 100)
    title: Mapped[Optional[str]] = mapped_column(String(500))
    caption: Mapped[Optional[str]] = mapped_column(Text)
    # YouTube грузит локальный файл; Instagram качает по публичному HTTPS URL
    media_path: Mapped[Optional[str]] = mapped_column(String(1000))
    media_url: Mapped[Optional[str]] = mapped_column(String(2048))
    # Результат публикации
    external_id: Mapped[Optional[str]] = mapped_column(String(255))
    external_url: Mapped[Optional[str]] = mapped_column(String(2048))
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # Сырой ответ платформы / служебные флаги (в БД jsonb)
    extra: Mapped[Optional[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class GeneratedScript(Base):
    __tablename__ = "generated_scripts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Формат ролика (top3/facts/results) — ключ из services/video/formats.py
    format: Mapped[str] = mapped_column(String(30), nullable=False)
    # Визуальный стиль из variety (minimal/neon/sport/cinema)
    style: Mapped[Optional[str]] = mapped_column(String(50))
    # Тип и человекочитаемая ссылка на тему (source_mode тем)
    topic_type: Mapped[Optional[str]] = mapped_column(String(50))
    topic_ref: Mapped[Optional[str]] = mapped_column(String(500))
    # Результат LLM по единому контракту
    title: Mapped[Optional[str]] = mapped_column(String(500))
    hook_text: Mapped[Optional[str]] = mapped_column(Text)
    scenes: Mapped[Optional[dict]] = mapped_column(JSON)      # массив сцен (jsonb в БД)
    cta_text: Mapped[Optional[str]] = mapped_column(Text)
    # Полная комбинация variety (voice/music/structure) — воспроизводимость
    variety: Mapped[Optional[dict]] = mapped_column(JSON)
    # Реальные числа, скормленные LLM — аудит анти-галлюцинации
    source_data: Mapped[Optional[dict]] = mapped_column(JSON)
    # Какая LLM-модель сгенерила скрипт
    model: Mapped[Optional[str]] = mapped_column(String(100))
    # draft/ready/used — жизненный цикл скрипта
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class SystemAlert(Base):
    """Системный алерт для админки (Фаза 9, приоритет 3).

    Единый канал сигналов о здоровье видео-фабрики -> читается в /admin.
    НЕ Telegram: управление роликами идёт из админки, туда же и сигналы.

    Категории (category):
      publish_fail   — публикация исчерпала попытки и упала окончательно
      quota_hit      — платформа вернула quotaExceeded (YouTube 10k units/сут)
      token_expiring — токен истекает через N дней (IG long-lived ~60д, YT refresh)
      token_dead     — refresh/access токен отозван/недействителен -> фабрика встала
      render_fail    — рендер-джоб упал окончательно

    severity: info | warning | critical
      warning  — есть запас времени (токен истекает, единичный провал)
      critical — фабрика встала или потеряны данные (токен мёртв, дубль-риск)

    dedup_key: защита от спама одинаковыми алертами. Health-check гоняется
      часто; вместо N строк "IG истекает" держим одну активную по ключу.
      NULL = дедуп не применяется (разовые события вроде render_fail #id).
    """
    __tablename__ = "system_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    severity: Mapped[str] = mapped_column(String(20), nullable=False, default="warning", index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    message: Mapped[Optional[str]] = mapped_column(Text)
    # Ключ дедупликации активных алертов (напр. "token_expiring:instagram").
    dedup_key: Mapped[Optional[str]] = mapped_column(String(200), index=True)
    # Произвольный контекст: platform, job_id, days_left, units и т.п. (jsonb)
    meta: Mapped[Optional[dict]] = mapped_column(JSON)
    # false = активный (виден в админке), true = разобран/погашен
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # Привязка алерта к конкретному видео-джобу/публикации (Фаза 10).
    # ON DELETE SET NULL: удаление джоба не должно уносить историю алертов.
    related_job_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("video_render_jobs.id", ondelete="SET NULL")
    )
    related_publish_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("video_publish_jobs.id", ondelete="SET NULL")
    )


class VideoAutopilotSlot(Base):
    """Слот автопилота: одна публикация в сутки в заданное время.

    ПОЧЕМУ НЕ CRON: пакет croniter в образе scheduler отсутствует, из-за
    чего прошлый автопилот молча не запускался ни разу. Явное 'HH:MM' + tz
    снимает зависимость, читается человеком и корректно переживает переход
    на зимнее/летнее время через ZoneInfo.

    last_launched_date ('YYYY-MM-DD' по tz слота) — защита от повторного
    запуска слота в те же сутки, если поллер тикнул дважды.
    """
    __tablename__ = "video_autopilot_slots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    # Локальное время публикации в таймзоне tz, формат 'HH:MM'
    slot_time: Mapped[str] = mapped_column(String(5), nullable=False)
    tz: Mapped[str] = mapped_column(String(50), nullable=False, default="Europe/Moscow")
    platforms: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    # За сколько минут ДО слота стартует рендер (CPU-сборка идёт минуты,
    # рендерить в момент публикации = гарантированно опоздать).
    lead_time_min: Mapped[int] = mapped_column(Integer, nullable=False, default=90)
    last_launched_date: Mapped[Optional[str]] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)


class ClipsJob(Base):
    """Задание на ролик-хайлайт (Фаза Clips).

    ПОЧЕМУ ОТДЕЛЬНАЯ ТАБЛИЦА, а не поля в video_render_jobs:
      у клипов свой конвейер с шестью чекпоинтами (search -> download ->
      detect -> select -> overlay -> compose) и тяжёлый промежуточный
      артефакт (raw-хайлайт 300-500 МБ). В video_render_jobs эти поля были
      бы NULL у всех фейслес-роликов, а поллер фейслеса (status='pending')
      начал бы подхватывать клипы и гонять их через свой оркестратор.

    МОСТ К ПУБЛИКАЦИИ: когда ролик собран, создаётся строка VideoRenderJob
      (format='clips', status='done', output_path=...) и её id пишется в
      render_job_id. Дальше публикация идёт ШТАТНЫМ путём —
      job_poll_publish_queue + publish_job_service, без единой правки.
      Фейслес-поллер такую строку не увидит: он берёт только 'pending'.

    СНИМОК МАТЧА И АНАЛИТИКИ (home_team..analytics) — не дубль ради дубля:
      исторического матча может не быть в matches, а latest_predictions.json
      перезаписывается каждый час. Без снимка ролик нельзя пересобрать и
      нельзя ответить, какие именно цифры мы показали в кадре. Это аудит.

    БЕЗ UNIQUE(match_id, mode): пересборка того же матча — легальный
      сценарий (другой набор моментов, другой голос). От случайных дублей
      защищает предупреждение в API, а не констрейнт, который потом
      блокирует осознанный повтор.
    """
    __tablename__ = "clips_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    # 'recent' — матч из свежего тура; 'historical' — архивный.
    # Разные пулы источников (официальный канал лиги vs клубные каналы)
    # и разная логика отбора матча, поэтому режим фиксируется в строке.
    mode: Mapped[str] = mapped_column(String(20), nullable=False, default="recent", index=True)

    # ON DELETE SET NULL: удаление матча не убивает готовый ролик.
    match_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("matches.id", ondelete="SET NULL"), index=True
    )

    # --- Снимок матча (переживает удаление match и перезапись predictions) ---
    home_team: Mapped[Optional[str]] = mapped_column(String(200))
    away_team: Mapped[Optional[str]] = mapped_column(String(200))
    league_code: Mapped[Optional[str]] = mapped_column(String(10), index=True)
    league_name: Mapped[Optional[str]] = mapped_column(String(200))
    match_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    home_score: Mapped[Optional[int]] = mapped_column(Integer)
    away_score: Mapped[Optional[int]] = mapped_column(Integer)

    # Снимок наших цифр, реально попавших в озвучку/оверлей:
    # {'prob_1':52.0,'prob_x':31.0,'prob_2':17.0,'home_xg':1.84,'away_xg':1.10}
    analytics: Mapped[Optional[dict]] = mapped_column(JSON)

    # Multi-source support (v2)
    source_type: Mapped[Optional[str]] = mapped_column(String(20))  # youtube|vimeo|dailymotion|direct|local
    video_sources: Mapped[Optional[dict]] = mapped_column(JSON)     # прямые ссылки
    
    # LLM-генерированный сценарий (v2)
    generated_script: Mapped[Optional[dict]] = mapped_column(JSON)  # {"scenes": [...]}


    # --- Состояние конвейера ---
    # pending -> running -> done | failed
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending", index=True)
    # Последний ЗАВЕРШЁННЫЙ чекпоинт: search|download|detect|select|overlay|compose|bridge
    step: Mapped[Optional[str]] = mapped_column(String(30))
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text)

    # --- Источник (авторское право: чем доказываем легальность) ---
    source_url: Mapped[Optional[str]] = mapped_column(String(1000))
    source_channel_id: Mapped[Optional[str]] = mapped_column(String(100), index=True)
    source_title: Mapped[Optional[str]] = mapped_column(String(500))
    source_duration_sec: Mapped[Optional[float]] = mapped_column(Float)
    # True = канал из белого списка OFFICIAL_CHANNELS (не фолбэк).
    source_official: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # --- Артефакты на диске ---
    raw_path: Mapped[Optional[str]] = mapped_column(String(1000))
    scenes: Mapped[Optional[dict]] = mapped_column(JSON)     # вывод detector
    selected: Mapped[Optional[dict]] = mapped_column(JSON)   # вывод scorer (топ-N моментов)
    output_path: Mapped[Optional[str]] = mapped_column(String(1000))
    thumbnail_path: Mapped[Optional[str]] = mapped_column(String(1000))
    duration_sec: Mapped[Optional[float]] = mapped_column(Float)

    # --- Мост к публикации ---
    render_job_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("video_render_jobs.id", ondelete="SET NULL"), index=True
    )
    # Автоодобрение после сборки (полуавтомат по умолчанию = False).
    auto_approve: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    target_platforms: Mapped[Optional[list[str]]] = mapped_column(ARRAY(Text))

    # raw/ удалён политикой хранения (см. cleanup_clips)
    files_cleaned_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
