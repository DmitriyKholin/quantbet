"""system_alerts — единый канал алертов для админки (Фаза 9, приоритет 3)

Revision ID: 2026_08_26_system_alerts
Revises: 2026_08_23_publish_jobs
Create Date: 2026-08-26

РУКОПИСНАЯ ревизия. autogenerate на этой БД ЗАПРЕЩЁН:
5 ML/SEO-таблиц (elo_ratings, match_elo, match_xg, model_predictions,
seo_dynamic_widgets) созданы raw SQL вне Base -> автоген их дропнет.

Ревизия трогает РОВНО одну НОВУЮ таблицу:
  CREATE TABLE system_alerts
Ни одного ALTER/DROP существующих объектов. Ни одной чужой таблицы.

Назначение: сигналы о здоровье видео-фабрики читаются в /admin
(провал публикации, quotaExceeded, истечение/смерть токенов, провал рендера).
НЕ Telegram — управление роликами идёт из админки, туда же и сигналы.

dedup_key: health-check гоняется часто. Чтобы не плодить одинаковые
активные алерты ("IG истекает"), сервис делает upsert по dedup_key.
Индекс по dedup_key поддерживает этот поиск. NULL = дедуп не применяется.

is_resolved DEFAULT false: новый алерт всегда активен (виден в админке),
гасится явно оператором либо автоматически, когда причина ушла.
"""
from alembic import op
import sqlalchemy as sa


revision = "2026_08_26_system_alerts"
down_revision = "2026_08_23_publish_jobs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "system_alerts",
        sa.Column("id", sa.Integer(), nullable=False),
        # info | warning | critical
        sa.Column("severity", sa.String(length=20), nullable=False,
                  server_default=sa.text("'warning'")),
        # publish_fail | quota_hit | token_expiring | token_dead | render_fail
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
        # ключ дедупликации активных алертов (напр. "token_expiring:instagram")
        sa.Column("dedup_key", sa.String(length=200), nullable=True),
        # контекст: platform, job_id, days_left, units и т.п. (jsonb)
        sa.Column("meta", sa.JSON(), nullable=True),
        # false = активный (виден в админке), true = разобран
        sa.Column("is_resolved", sa.Boolean(), nullable=False,
                  server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False,
                  server_default=sa.text("now()")),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    # индексы под выборку админки: активные алерты по категории/severity,
    # свежие сверху, поиск по dedup_key при upsert.
    op.create_index("idx_system_alerts_severity", "system_alerts", ["severity"])
    op.create_index("idx_system_alerts_category", "system_alerts", ["category"])
    op.create_index("idx_system_alerts_dedup_key", "system_alerts", ["dedup_key"])
    op.create_index("idx_system_alerts_is_resolved", "system_alerts", ["is_resolved"])
    op.create_index("idx_system_alerts_created_at", "system_alerts", ["created_at"])


def downgrade() -> None:
    # Строго зеркально upgrade(). Ничего чужого не касается.
    op.drop_index("idx_system_alerts_created_at", table_name="system_alerts")
    op.drop_index("idx_system_alerts_is_resolved", table_name="system_alerts")
    op.drop_index("idx_system_alerts_dedup_key", table_name="system_alerts")
    op.drop_index("idx_system_alerts_category", table_name="system_alerts")
    op.drop_index("idx_system_alerts_severity", table_name="system_alerts")
    op.drop_table("system_alerts")
