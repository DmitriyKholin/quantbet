"""add subtitles_path to video_render_jobs

Revision ID: 2026_08_19_subtitles_path
Revises: 2026_05_01_breakdowns
Create Date: 2026-08-19
"""
from alembic import op
import sqlalchemy as sa

revision = "2026_08_19_subtitles_path"
down_revision = "2026_05_01_breakdowns"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "video_render_jobs",
        sa.Column("subtitles_path", sa.String(length=1000), nullable=True),
    )


def downgrade():
    op.drop_column("video_render_jobs", "subtitles_path")
