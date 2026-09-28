"""add legendary matches fields

Revision ID: legendary_matches_001
Revises: 2026_08_28_video_autopilot_slots
Create Date: 2026-09-03 14:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSON

revision = 'legendary_matches_001'
down_revision = '2026_08_28_autopilot'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('matches', sa.Column('is_legendary', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('matches', sa.Column('tags', JSON, nullable=True))
    op.add_column('matches', sa.Column('video_sources', JSON, nullable=True))
    op.create_index('ix_matches_is_legendary', 'matches', ['is_legendary'])

def downgrade():
    op.drop_index('ix_matches_is_legendary')
    op.drop_column('matches', 'video_sources')
    op.drop_column('matches', 'tags')
    op.drop_column('matches', 'is_legendary')
