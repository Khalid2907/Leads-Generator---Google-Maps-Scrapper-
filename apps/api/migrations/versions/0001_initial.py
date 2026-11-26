"""Initial PostgreSQL 16 + PostGIS 3.4 schema for MapLead.

Revision ID: 0001_initial
Revises: None
Create Date: 2026-11-26
"""

from __future__ import annotations

from alembic import op

import app.models  # noqa: F401
from app.db import Base

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: tuple[str, ...] | None = None
depends_on: tuple[str, ...] | None = None

MIGRATED_TABLES: frozenset[str] = frozenset(Base.metadata.tables.keys())


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
