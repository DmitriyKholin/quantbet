"""add_market_calibration_fields

Revision ID: add_market_calibration_fields
Revises: 5e2140c3b080
Create Date: 2026-04-10 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'add_market_calibration_fields'
down_revision: Union[str, Sequence[str], None] = '5e2140c3b080'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('bet_decisions', sa.Column('market_type', sa.String(length=50), nullable=True))
    op.add_column('bet_decisions', sa.Column('selection_name', sa.String(length=50), nullable=True))
    op.add_column('bet_decisions', sa.Column('calibrated_prob', sa.Float(), nullable=True))
    op.add_column('bet_decisions', sa.Column('calibration_version', sa.String(length=100), nullable=True))
    op.add_column('bet_decisions', sa.Column('result_hit', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('bet_decisions', 'result_hit')
    op.drop_column('bet_decisions', 'calibration_version')
    op.drop_column('bet_decisions', 'calibrated_prob')
    op.drop_column('bet_decisions', 'selection_name')
    op.drop_column('bet_decisions', 'market_type')
