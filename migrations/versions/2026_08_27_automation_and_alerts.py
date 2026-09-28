"""video_automation_rules + system_alerts.related_job_id/related_publish_id

Revision ID: 2026_08_27_auto_alerts
Revises: 2026_08_26_system_alerts
Create Date: 2026-08-27

Идемпотентно (IF NOT EXISTS): DDL мог быть применён вручную на прод-БД.
Таблица алертов называется system_alerts (не alerts).
"""
from alembic import op

revision = "2026_08_27_auto_alerts"
down_revision = "2026_08_26_system_alerts"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE IF NOT EXISTS video_automation_rules (
            id SERIAL PRIMARY KEY,
            enabled BOOLEAN NOT NULL DEFAULT true,
            format VARCHAR(50) NOT NULL,
            schedule_cron VARCHAR(100) NOT NULL,
            platforms TEXT[] NOT NULL,
            auto_approve BOOLEAN NOT NULL DEFAULT false,
            match_filter JSONB,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS ix_video_automation_rules_enabled "
               "ON video_automation_rules(enabled)")
    op.execute("""
        ALTER TABLE system_alerts
            ADD COLUMN IF NOT EXISTS related_job_id INTEGER
                REFERENCES video_render_jobs(id) ON DELETE SET NULL,
            ADD COLUMN IF NOT EXISTS related_publish_id INTEGER
                REFERENCES video_publish_jobs(id) ON DELETE SET NULL
    """)


def downgrade():
    op.execute("ALTER TABLE system_alerts DROP COLUMN IF EXISTS related_publish_id")
    op.execute("ALTER TABLE system_alerts DROP COLUMN IF EXISTS related_job_id")
    op.execute("DROP INDEX IF EXISTS ix_video_automation_rules_enabled")
    op.execute("DROP TABLE IF EXISTS video_automation_rules")
