"""add clips v2 fields

Revision ID: clips_v2_fields
Revises: legendary_matches_001
Create Date: 2026-09-03 15:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSON

revision = 'clips_v2_fields'
down_revision = 'legendary_matches_001'
branch_labels = None
depends_on = None

def upgrade():
    # ClipsJob новые поля
    op.add_column('clips_jobs', sa.Column('source_type', sa.String(20), nullable=True))
    op.add_column('clips_jobs', sa.Column('video_sources', JSON, nullable=True))
    op.add_column('clips_jobs', sa.Column('generated_script', JSON, nullable=True))

def downgrade():
    op.drop_column('clips_jobs', 'generated_script')
    op.drop_column('clips_jobs', 'video_sources')
    op.drop_column('clips_jobs', 'source_type')
