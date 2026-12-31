"""Mapeamento ORM (SQLAlchemy 2.x, estilo tipado). Portável entre SQLite e PostgreSQL."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# PK: bigint no Postgres, INTEGER PRIMARY KEY (autoincremental) no SQLite.
PK = BigInteger().with_variant(Integer, "sqlite")


class Base(DeclarativeBase):
    pass


class RecentFileRow(Base):
    __tablename__ = "recent_files"

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    path: Mapped[str] = mapped_column(String(1024), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    last_opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SnapshotRow(Base):
    __tablename__ = "diagram_snapshots"

    id: Mapped[int] = mapped_column(PK, primary_key=True, autoincrement=True)
    document_key: Mapped[str] = mapped_column(String(1024), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(String(32), nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)


class SettingRow(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
