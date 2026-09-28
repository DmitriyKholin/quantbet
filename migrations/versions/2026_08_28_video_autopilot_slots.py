"""video factory: auto_approve/target_platforms/publish_at + autopilot slots

Revision ID: 2026_08_28_autopilot
Revises: 2026_08_27_auto_alerts
Create Date: 2026-08-28

ЧТО ДЕЛАЕТ (только НАШИ таблицы видео-фабрики, чужого не касается):
  1. video_render_jobs: +auto_approve, +target_platforms, +publish_at
     Раньше признак автоодобрения протаскивали строкой в source_ref
     ("auto_approve") — смысловое поле подменялось меткой. Теперь колонка.
  2. video_autopilot_slots: новая таблица слотов автопилота.
     Вместо cron-строк — явное время HH:MM + таймзона. Причина: пакет
     croniter в образе scheduler ОТСУТСТВУЕТ (проверено), из-за чего
     автопилот молча не запускался ни разу. Отказ от cron убирает
     зависимость и пересборку образа.
  3. DROP video_automation_rules — таблица ПУСТАЯ (0 строк, проверено),
     её заменяет video_autopilot_slots. Потери данных нет.

Идемпотентно (IF NOT EXISTS) — часть DDL могла быть применена руками.
"""
from alembic import op

revision = "2026_08_28_autopilot"
down_revision = "2026_08_27_auto_alerts"
branch_labels = None
depends_on = None


def upgrade():
    # --- 1. Расширение render-джоба ---
    op.execute("""
        ALTER TABLE video_render_jobs
            ADD COLUMN IF NOT EXISTS auto_approve BOOLEAN NOT NULL DEFAULT false,
            ADD COLUMN IF NOT EXISTS target_platforms TEXT[],
            ADD COLUMN IF NOT EXISTS publish_at TIMESTAMPTZ
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS idx_video_render_jobs_publish_at "
        "ON video_render_jobs(publish_at)"
    )

    # --- 2. Слоты автопилота ---
    op.execute("""
        CREATE TABLE IF NOT EXISTS video_autopilot_slots (
            id SERIAL PRIMARY KEY,
            enabled BOOLEAN NOT NULL DEFAULT false,
            slot_time VARCHAR(5) NOT NULL,
            tz VARCHAR(50) NOT NULL DEFAULT 'Europe/Moscow',
            platforms TEXT[] NOT NULL DEFAULT ARRAY['instagram','youtube']::TEXT[],
            lead_time_min INTEGER NOT NULL DEFAULT 90,
            last_launched_date VARCHAR(10),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_video_autopilot_slots_enabled "
        "ON video_autopilot_slots(enabled)"
    )
    # Три слота из ТЗ: 13:00 / 17:00 / 18:00 МСК. Создаются ВЫКЛЮЧЕННЫМИ —
    # автопилот не должен включиться сам от факта миграции.
    op.execute("""
        INSERT INTO video_autopilot_slots (enabled, slot_time, tz, platforms)
        SELECT * FROM (VALUES
            (false, '13:00', 'Europe/Moscow', ARRAY['instagram','youtube']::TEXT[]),
            (false, '17:00', 'Europe/Moscow', ARRAY['instagram','youtube']::TEXT[]),
            (false, '18:00', 'Europe/Moscow', ARRAY['instagram','youtube']::TEXT[])
        ) AS v(enabled, slot_time, tz, platforms)
        WHERE NOT EXISTS (SELECT 1 FROM video_autopilot_slots)
    """)

    # --- 3. Снос пустой предшественницы ---
    op.execute("DROP TABLE IF EXISTS video_automation_rules")


def downgrade():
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
    op.execute("DROP TABLE IF EXISTS video_autopilot_slots")
    op.execute("DROP INDEX IF EXISTS idx_video_render_jobs_publish_at")
    op.execute("""
        ALTER TABLE video_render_jobs
            DROP COLUMN IF EXISTS publish_at,
            DROP COLUMN IF EXISTS target_platforms,
            DROP COLUMN IF EXISTS auto_approve
    """)
