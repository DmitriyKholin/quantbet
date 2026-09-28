"""add programmatic seo cache tables

Revision ID: 2026_04_29_1115
Revises: add_market_calibration_fields
Create Date: 2026-04-29
"""

from alembic import op


revision = "2026_04_29_1115"
down_revision = "add_market_calibration_fields"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS seo_pages (
            id SERIAL PRIMARY KEY,
            slug VARCHAR(255) NOT NULL,
            entity_type VARCHAR(50) NOT NULL,
            entity_id INTEGER NULL,
            url VARCHAR(500) NOT NULL UNIQUE,
            title VARCHAR(500) NOT NULL,
            description VARCHAR(1000) NOT NULL,
            h1 VARCHAR(500) NOT NULL,
            intro TEXT NULL,
            plain_explanation TEXT NULL,
            faq_json JSONB NULL,
            links_json JSONB NULL,
            data_json JSONB NULL,
            canonical VARCHAR(500) NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'draft',
            indexable BOOLEAN NOT NULL DEFAULT FALSE,
            seo_score INTEGER NOT NULL DEFAULT 0,
            last_generated_at TIMESTAMPTZ NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            CONSTRAINT uq_seo_page_entity_slug UNIQUE (entity_type, slug)
        );
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_seo_pages_slug ON seo_pages (slug);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_seo_pages_entity_type ON seo_pages (entity_type);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_seo_pages_url ON seo_pages (url);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_seo_pages_status ON seo_pages (status);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_seo_pages_indexable ON seo_pages (indexable);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_seo_pages_seo_score ON seo_pages (seo_score);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_seo_pages_last_generated_at ON seo_pages (last_generated_at);")

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS seo_generation_logs (
            id SERIAL PRIMARY KEY,
            started_at TIMESTAMPTZ NOT NULL,
            finished_at TIMESTAMPTZ NULL,
            status VARCHAR(30) NOT NULL DEFAULT 'running',
            pages_total INTEGER NOT NULL DEFAULT 0,
            pages_created INTEGER NOT NULL DEFAULT 0,
            pages_updated INTEGER NOT NULL DEFAULT 0,
            errors_json JSONB NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_seo_generation_logs_started_at ON seo_generation_logs (started_at);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_seo_generation_logs_finished_at ON seo_generation_logs (finished_at);")
    op.execute("CREATE INDEX IF NOT EXISTS ix_seo_generation_logs_status ON seo_generation_logs (status);")


def downgrade():
    op.execute("DROP TABLE IF EXISTS seo_generation_logs;")
    op.execute("DROP TABLE IF EXISTS seo_pages;")
