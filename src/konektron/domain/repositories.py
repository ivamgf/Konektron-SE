"""Entidades persistidas e interfaces de repositório (implementadas na infraestrutura)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from types import TracebackType
from typing import Protocol


@dataclass(frozen=True, slots=True)
class RecentFile:
    path: str
    display_name: str
    last_opened_at: datetime
    pinned: bool = False


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Versão salva de um documento (histórico local)."""

    id: int | None
    document_key: str
    content: str
    reason: str  # "autosave" | "before_save" | "manual"
    created_at: datetime
    page_count: int = 1
    label: str = ""


class RecentFileRepository(Protocol):
    def touch(self, path: str, display_name: str, when: datetime) -> None: ...
    def list(self, limit: int) -> list[RecentFile]: ...
    def remove(self, path: str) -> None: ...


class SnapshotRepository(Protocol):
    def add(self, snapshot: Snapshot) -> int: ...
    def list_for(self, document_key: str, limit: int) -> list[Snapshot]: ...
    def get(self, snapshot_id: int) -> Snapshot | None: ...
    def prune(self, document_key: str, keep: int) -> int: ...


class SettingsRepository(Protocol):
    def get(self, key: str) -> str | None: ...
    def set(self, key: str, value: str) -> None: ...


class UnitOfWork(Protocol):
    """Agrupa os repositórios numa transação (controlada pelos services)."""

    @property
    def recent_files(self) -> RecentFileRepository: ...

    @property
    def snapshots(self) -> SnapshotRepository: ...

    @property
    def settings(self) -> SettingsRepository: ...

    def __enter__(self) -> UnitOfWork: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...
    def rollback(self) -> None: ...
