"""Repositórios SQLAlchemy e Unit of Work (mesmo código para SQLite e PostgreSQL)."""

from __future__ import annotations

from datetime import UTC, datetime
from types import TracebackType

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from konektron.domain.repositories import RecentFile, Snapshot
from konektron.infrastructure.orm import RecentFileRow, SettingRow, SnapshotRow


def _utc(value: datetime) -> datetime:
    # O SQLite devolve datas sem fuso; tudo é gravado em UTC.
    return value if value.tzinfo else value.replace(tzinfo=UTC)


class SqlRecentFileRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def touch(self, path: str, display_name: str, when: datetime) -> None:
        row = self._s.scalar(select(RecentFileRow).where(RecentFileRow.path == path))
        if row is None:
            self._s.add(
                RecentFileRow(
                    path=path,
                    display_name=display_name,
                    last_opened_at=when,
                    pinned=False,
                    created_at=when,
                    updated_at=when,
                )
            )
        else:
            row.display_name = display_name
            row.last_opened_at = when
            row.updated_at = when

    def list(self, limit: int) -> list[RecentFile]:
        rows = self._s.scalars(
            select(RecentFileRow)
            .order_by(RecentFileRow.pinned.desc(), RecentFileRow.last_opened_at.desc())
            .limit(limit)
        )
        return [RecentFile(r.path, r.display_name, _utc(r.last_opened_at), r.pinned) for r in rows]

    def remove(self, path: str) -> None:
        self._s.execute(delete(RecentFileRow).where(RecentFileRow.path == path))


class SqlSnapshotRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def add(self, snapshot: Snapshot) -> int:
        row = SnapshotRow(
            document_key=snapshot.document_key,
            content=snapshot.content,
            reason=snapshot.reason,
            label=snapshot.label,
            page_count=snapshot.page_count,
            created_at=snapshot.created_at,
        )
        self._s.add(row)
        self._s.flush()
        return int(row.id)

    def list_for(self, document_key: str, limit: int) -> list[Snapshot]:
        rows = self._s.scalars(
            select(SnapshotRow)
            .where(SnapshotRow.document_key == document_key)
            .order_by(SnapshotRow.created_at.desc(), SnapshotRow.id.desc())
            .limit(limit)
        )
        return [self._to_entity(r, with_content=False) for r in rows]

    def get(self, snapshot_id: int) -> Snapshot | None:
        row = self._s.get(SnapshotRow, snapshot_id)
        return None if row is None else self._to_entity(row, with_content=True)

    def prune(self, document_key: str, keep: int) -> int:
        ids = list(
            self._s.scalars(
                select(SnapshotRow.id)
                .where(SnapshotRow.document_key == document_key)
                .order_by(SnapshotRow.created_at.desc(), SnapshotRow.id.desc())
                .offset(keep)
            )
        )
        if ids:
            self._s.execute(delete(SnapshotRow).where(SnapshotRow.id.in_(ids)))
        return len(ids)

    @staticmethod
    def _to_entity(row: SnapshotRow, *, with_content: bool) -> Snapshot:
        return Snapshot(
            id=int(row.id),
            document_key=row.document_key,
            content=row.content if with_content else "",
            reason=row.reason,
            created_at=_utc(row.created_at),
            page_count=row.page_count,
            label=row.label,
        )


class SqlSettingsRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def get(self, key: str) -> str | None:
        row = self._s.get(SettingRow, key)
        return None if row is None else row.value

    def set(self, key: str, value: str) -> None:
        now = datetime.now(UTC)
        row = self._s.get(SettingRow, key)
        if row is None:
            self._s.add(SettingRow(key=key, value=value, updated_at=now))
        else:
            row.value = value
            row.updated_at = now


class SqlUnitOfWork:
    """Uma sessão por unidade de trabalho; os services decidem quando fazer commit."""

    recent_files: SqlRecentFileRepository
    snapshots: SqlSnapshotRepository
    settings: SqlSettingsRepository

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._factory = session_factory
        self._session: Session | None = None

    def __enter__(self) -> SqlUnitOfWork:
        self._session = self._factory()
        self.recent_files = SqlRecentFileRepository(self._session)
        self.snapshots = SqlSnapshotRepository(self._session)
        self.settings = SqlSettingsRepository(self._session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        assert self._session is not None
        if exc_type is not None:
            self._session.rollback()
        self._session.close()
        self._session = None

    def commit(self) -> None:
        assert self._session is not None
        self._session.commit()

    def rollback(self) -> None:
        assert self._session is not None
        self._session.rollback()
