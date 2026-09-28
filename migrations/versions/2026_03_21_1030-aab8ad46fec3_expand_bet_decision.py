"""expand bet_decision

Revision ID: aab8ad46fec3
Revises: c6a8e15cb197
Create Date: 2026-03-21 10:30:08.068371

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'aab8ad46fec3'
down_revision: Union[str, Sequence[str], None] = 'c6a8e15cb197'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'llm_cache',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('cache_key', sa.String(length=255), nullable=False),
        sa.Column('match_name', sa.String(length=255), nullable=False),
        sa.Column('bet_type', sa.String(length=50), nullable=False),
        sa.Column('response_data', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_llm_cache_cache_key'), 'llm_cache', ['cache_key'], unique=True)

    op.add_column(
        'bet_decisions',
        sa.Column('status', sa.String(length=20), server_default='recommended', nullable=False)
    )
    op.add_column('bet_decisions', sa.Column('stake_amount', sa.Float(), nullable=True))
    op.add_column('bet_decisions', sa.Column('pnl', sa.Float(), nullable=True))
    op.add_column('bet_decisions', sa.Column('placed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('bet_decisions', sa.Column('settled_at', sa.DateTime(timezone=True), nullable=True))

    op.create_index(op.f('ix_bet_decisions_match_id'), 'bet_decisions', ['match_id'], unique=False)
    op.create_index(op.f('ix_bet_decisions_status'), 'bet_decisions', ['status'], unique=False)
    op.create_index(op.f('ix_bet_decisions_timestamp'), 'bet_decisions', ['timestamp'], unique=False)

    op.add_column(
        'odds_snapshots',
        sa.Column('is_mock', sa.Boolean(), nullable=False, server_default=sa.text('false'))
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('odds_snapshots', 'is_mock')

    op.drop_index(op.f('ix_bet_decisions_timestamp'), table_name='bet_decisions')
    op.drop_index(op.f('ix_bet_decisions_status'), table_name='bet_decisions')
    op.drop_index(op.f('ix_bet_decisions_match_id'), table_name='bet_decisions')

    op.drop_column('bet_decisions', 'settled_at')
    op.drop_column('bet_decisions', 'placed_at')
    op.drop_column('bet_decisions', 'pnl')
    op.drop_column('bet_decisions', 'stake_amount')
    op.drop_column('bet_decisions', 'status')

    op.drop_index(op.f('ix_llm_cache_cache_key'), table_name='llm_cache')
    op.drop_table('llm_cache')
"""expand bet_decision

Revision ID: aab8ad46fec3
Revises: c6a8e15cb197
Create Date: 2026-03-21 10:30:08.068371

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'aab8ad46fec3'
down_revision: Union[str, Sequence[str], None] = 'c6a8e15cb197'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'llm_cache',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('cache_key', sa.String(length=255), nullable=False),
        sa.Column('match_name', sa.String(length=255), nullable=False),
        sa.Column('bet_type', sa.String(length=50), nullable=False),
        sa.Column('response_data', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_llm_cache_cache_key'), 'llm_cache', ['cache_key'], unique=True)

    op.add_column(
        'bet_decisions',
        sa.Column('status', sa.String(length=20), server_default='recommended', nullable=False)
    )
    op.add_column('bet_decisions', sa.Column('stake_amount', sa.Float(), nullable=True))
    op.add_column('bet_decisions', sa.Column('pnl', sa.Float(), nullable=True))
    op.add_column('bet_decisions', sa.Column('placed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('bet_decisions', sa.Column('settled_at', sa.DateTime(timezone=True), nullable=True))

    op.create_index(op.f('ix_bet_decisions_match_id'), 'bet_decisions', ['match_id'], unique=False)
    op.create_index(op.f('ix_bet_decisions_status'), 'bet_decisions', ['status'], unique=False)
    op.create_index(op.f('ix_bet_decisions_timestamp'), 'bet_decisions', ['timestamp'], unique=False)

    op.add_column(
        'odds_snapshots',
        sa.Column('is_mock', sa.Boolean(), nullable=False, server_default=sa.text('false'))
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('odds_snapshots', 'is_mock')

    op.drop_index(op.f('ix_bet_decisions_timestamp'), table_name='bet_decisions')
    op.drop_index(op.f('ix_bet_decisions_status'), table_name='bet_decisions')
    op.drop_index(op.f('ix_bet_decisions_match_id'), table_name='bet_decisions')

    op.drop_column('bet_decisions', 'settled_at')
    op.drop_column('bet_decisions', 'placed_at')
    op.drop_column('bet_decisions', 'pnl')
    op.drop_column('bet_decisions', 'stake_amount')
    op.drop_column('bet_decisions', 'status')

    op.drop_index(op.f('ix_llm_cache_cache_key'), table_name='llm_cache')
    op.drop_table('llm_cache')
