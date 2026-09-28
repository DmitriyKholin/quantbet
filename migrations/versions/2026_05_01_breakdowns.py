"""add breakdowns table

Revision ID: 2026_05_01_breakdowns
Revises: 2026_04_29_1115
Create Date: 2026-05-01
"""
from alembic import op
import sqlalchemy as sa

revision = "2026_05_01_breakdowns"
down_revision = "2026_04_29_1115"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "breakdowns",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("match_id", sa.Integer(), nullable=True),
        sa.Column("slug", sa.String(length=255), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("data_json", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=30), server_default="draft", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_breakdowns_slug"),
    )
    op.create_index("ix_breakdowns_match_id", "breakdowns", ["match_id"])
    op.create_index("ix_breakdowns_slug", "breakdowns", ["slug"])


def downgrade():
    op.drop_index("ix_breakdowns_slug", table_name="breakdowns")
    op.drop_index("ix_breakdowns_match_id", table_name="breakdowns")
    op.drop_table("breakdowns")
