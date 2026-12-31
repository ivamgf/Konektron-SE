"""Esquema inicial: arquivos recentes, histórico de versões e preferências.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-18
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

PK = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "recent_files",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column("path", sa.String(1024), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("last_opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pinned", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("path", name="uq_recent_files_path"),
    )
    op.create_index("ix_recent_files_last_opened_at", "recent_files", ["last_opened_at"])

    op.create_table(
        "diagram_snapshots",
        sa.Column("id", PK, primary_key=True, autoincrement=True),
        sa.Column("document_key", sa.String(1024), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("reason", sa.String(32), nullable=False),
        sa.Column("label", sa.String(255), nullable=False, server_default=""),
        sa.Column("page_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_diagram_snapshots_document_key", "diagram_snapshots", ["document_key"])
    op.create_index("ix_diagram_snapshots_created_at", "diagram_snapshots", ["created_at"])

    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(128), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("app_settings")
    op.drop_index("ix_diagram_snapshots_created_at", table_name="diagram_snapshots")
    op.drop_index("ix_diagram_snapshots_document_key", table_name="diagram_snapshots")
    op.drop_table("diagram_snapshots")
    op.drop_index("ix_recent_files_last_opened_at", table_name="recent_files")
    op.drop_table("recent_files")
