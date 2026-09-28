"""add music_attribution to video_render_jobs

Revision ID: 2026_08_20_music_attr
Revises: 2026_08_19_subtitles_path
Create Date: 2026-08-20
"""
from alembic import op
import sqlalchemy as sa

revision = "2026_08_20_music_attr"
down_revision = "2026_08_19_subtitles_path"
branch_labels = None
depends_on = None


def upgrade():
    # IF NOT EXISTS -> идемпотентно (наша БД уже имеет колонку из ALTER)
    op.execute(
        "ALTER TABLE video_render_jobs "
        "ADD COLUMN IF NOT EXISTS music_attribution VARCHAR(500)"
    )


def downgrade():
    op.execute("ALTER TABLE video_render_jobs DROP COLUMN IF EXISTS music_attribution")
