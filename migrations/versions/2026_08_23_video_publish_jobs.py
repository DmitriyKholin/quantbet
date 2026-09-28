"""video_publish_jobs + review-поля в video_render_jobs (Фаза 8)

Revision ID: 2026_08_23_publish_jobs
Revises: 2026_08_20_music_attr
Create Date: 2026-08-23

РУКОПИСНАЯ ревизия. autogenerate на этой БД ЗАПРЕЩЁН:
5 ML/SEO-таблиц (elo_ratings, match_elo, match_xg, model_predictions,
seo_dynamic_widgets) созданы raw SQL вне Base -> автоген их дропнет.

Ревизия трогает РОВНО две НАШИ таблицы:
  1. CREATE TABLE video_publish_jobs          (новая, 1 строка = 1 платформа)
  2. ALTER  TABLE video_render_jobs ADD COLUMN review_status / reviewed_at / files_cleaned_at
Ни одного DROP существующих объектов. Ни одной чужой таблицы.

Почему 1 строка = 1 платформа, а не колонки yt_url/ig_url в render_job:
у YouTube и Instagram НЕЗАВИСИМЫЕ статусы, ретраи и ошибки. Правило
"IG залил, YT упал -> файл НЕ удалять" без отдельных строк не выражается.

UNIQUE(video_render_job_id, platform) — защита от двойного постинга
(самый дорогой баг: дубль ролика в ленте).

dry_run DEFAULT true — по умолчанию ничего реально не публикуется.
review_status DEFAULT 'pending_review' — существующие джобы (1,3,5) НЕ улетят
в прод автоматически: полуавтомат требует явного одобрения в админке.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "2026_08_23_publish_jobs"
down_revision = "2026_08_20_music_attr"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- 1. Новая таблица: задание на публикацию (одна на платформу) ---
    op.create_table(
        "video_publish_jobs",
        sa.Column("id", sa.Integer(), nullable=False),
        # владелец: удалили рендер-джоб -> удалились и его публикации
        sa.Column("video_render_job_id", sa.Integer(), nullable=False),
        # 'youtube' | 'instagram'
        sa.Column("platform", sa.String(length=30), nullable=False),
        # pending -> publishing -> done | failed | skipped
        sa.Column("status", sa.String(length=30), nullable=False,
                  server_default=sa.text("'pending'")),
        # true = прогон без реального обращения к API платформы
        sa.Column("dry_run", sa.Boolean(), nullable=False,
                  server_default=sa.text("true")),
        # счётчик попыток (ограничитель бесконечных ретраев)
        sa.Column("attempts", sa.Integer(), nullable=False,
                  server_default=sa.text("0")),
        # снимок того, что реально ушло на платформу (YT: title<=100)
        sa.Column("title", sa.String(length=500), nullable=True),
        sa.Column("caption", sa.Text(), nullable=True),
        # YouTube грузит локальный файл, Instagram качает по публичному URL
        sa.Column("media_path", sa.String(length=1000), nullable=True),
        sa.Column("media_url", sa.String(length=2048), nullable=True),
        # результат: id поста на платформе + ссылка на него
        sa.Column("external_id", sa.String(length=255), nullable=True),
        sa.Column("external_url", sa.String(length=2048), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        # слоты постинга (10:00 / 15:00 / 20:00)
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        # сырой ответ платформы / служебные флаги
        sa.Column("extra", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["video_render_job_id"], ["video_render_jobs.id"], ondelete="CASCADE"
        ),
        sa.UniqueConstraint(
            "video_render_job_id", "platform",
            name="uq_video_publish_jobs_job_platform",
        ),
    )
    # индексы под запросы поллера. Отдельный индекс по video_render_job_id НЕ нужен:
    # его покрывает UNIQUE(video_render_job_id, platform) своим ведущим столбцом.
    op.create_index("idx_video_publish_jobs_status", "video_publish_jobs", ["status"])
    op.create_index("idx_video_publish_jobs_scheduled_at", "video_publish_jobs", ["scheduled_at"])
    op.create_index("idx_video_publish_jobs_platform", "video_publish_jobs", ["platform"])

    # --- 2. Review-контур в существующей таблице (ADD COLUMN, ничего не удаляем) ---
    # PG11+: ADD COLUMN NOT NULL DEFAULT не переписывает таблицу (мгновенно).
    op.add_column(
        "video_render_jobs",
        sa.Column("review_status", sa.String(length=20), nullable=False,
                  server_default=sa.text("'pending_review'")),
    )
    op.add_column(
        "video_render_jobs",
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    # проставляется ТОЛЬКО после успешной публикации на всех платформах + grace
    op.add_column(
        "video_render_jobs",
        sa.Column("files_cleaned_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "idx_video_render_jobs_review_status", "video_render_jobs", ["review_status"]
    )


def downgrade() -> None:
    # Строго зеркально upgrade(). Ничего чужого не касается.
    op.drop_index("idx_video_render_jobs_review_status", table_name="video_render_jobs")
    op.drop_column("video_render_jobs", "files_cleaned_at")
    op.drop_column("video_render_jobs", "reviewed_at")
    op.drop_column("video_render_jobs", "review_status")
    op.drop_index("idx_video_publish_jobs_platform", table_name="video_publish_jobs")
    op.drop_index("idx_video_publish_jobs_scheduled_at", table_name="video_publish_jobs")
    op.drop_index("idx_video_publish_jobs_status", table_name="video_publish_jobs")
    op.drop_table("video_publish_jobs")
