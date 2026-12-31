"""Testes dos services com um Unit of Work em memória (sem banco)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import count
from pathlib import Path
from types import TracebackType

import pytest

from konektron.application.services import DocumentService, HistoryService, SettingsService
from konektron.domain.exceptions import SnapshotNotFoundError
from konektron.domain.flow import FlowMode
from konektron.domain.repositories import RecentFile, Snapshot
from konektron.domain.uml_catalog import UmlCatalog
from konektron.infrastructure.drawio_codec import DrawioCodec


class MemoryStore:
    def __init__(self) -> None:
        self.recent: dict[str, RecentFile] = {}
        self.snapshots: dict[int, Snapshot] = {}
        self.settings: dict[str, str] = {}
        self.ids = count(1)


class MemoryUow:
    def __init__(self, store: MemoryStore) -> None:
        self.store = store
        self.recent_files = self
        self.snapshots = _Snaps(store)
        self.settings = _Settings(store)
        self.committed = False

    def __enter__(self) -> MemoryUow:
        return self

    def __exit__(self, a: type[BaseException] | None, b: BaseException | None, c: TracebackType | None) -> None:
        pass

    def commit(self) -> None:
        self.committed = True

    def rollback(self) -> None:
        pass

    # RecentFileRepository
    def touch(self, path: str, display_name: str, when: datetime) -> None:
        self.store.recent[path] = RecentFile(path, display_name, when)

    def list(self, limit: int) -> list[RecentFile]:
        return sorted(self.store.recent.values(), key=lambda r: r.last_opened_at, reverse=True)[:limit]

    def remove(self, path: str) -> None:
        self.store.recent.pop(path, None)


class _Snaps:
    def __init__(self, store: MemoryStore) -> None:
        self.store = store

    def add(self, snapshot: Snapshot) -> int:
        new_id = next(self.store.ids)
        self.store.snapshots[new_id] = Snapshot(new_id, snapshot.document_key, snapshot.content, snapshot.reason,
                                                snapshot.created_at, snapshot.page_count, snapshot.label)
        return new_id

    def list_for(self, key: str, limit: int) -> list[Snapshot]:
        rows = [s for s in self.store.snapshots.values() if s.document_key == key]
        return sorted(rows, key=lambda s: (s.created_at, s.id), reverse=True)[:limit]

    def get(self, snapshot_id: int) -> Snapshot | None:
        return self.store.snapshots.get(snapshot_id)

    def prune(self, key: str, keep: int) -> int:
        doomed = self.list_for(key, 10_000)[keep:]
        for s in doomed:
            del self.store.snapshots[s.id]  # type: ignore[arg-type]
        return len(doomed)


class _Settings:
    def __init__(self, store: MemoryStore) -> None:
        self.store = store

    def get(self, key: str) -> str | None:
        return self.store.settings.get(key)

    def set(self, key: str, value: str) -> None:
        self.store.settings[key] = value


@pytest.fixture
def store() -> MemoryStore:
    return MemoryStore()


@pytest.fixture
def clock() -> object:
    ticks = count()
    base = datetime(2026, 11, 18, tzinfo=UTC)
    return lambda: base + timedelta(seconds=next(ticks))


@pytest.fixture
def services(store: MemoryStore, clock: object) -> tuple[DocumentService, HistoryService, SettingsService]:
    codec = DrawioCodec()
    factory = lambda: MemoryUow(store)  # noqa: E731
    history = HistoryService(codec, factory, clock)  # type: ignore[arg-type]
    documents = DocumentService(codec, factory, history, UmlCatalog(), clock)  # type: ignore[arg-type]
    return documents, history, SettingsService(factory)  # type: ignore[arg-type]


def test_new_document_uses_diagram_type_name(services: tuple[DocumentService, HistoryService, SettingsService]) -> None:
    documents, _, _ = services
    opened = documents.new_document("sequence")
    assert opened.document.pages[0].name == "Diagrama de Sequência"
    assert opened.path is None and opened.document_key.startswith("untitled:")


def test_save_keeps_previous_version_and_registers_recent(
    services: tuple[DocumentService, HistoryService, SettingsService], tmp_path: Path, store: MemoryStore
) -> None:
    documents, history, _ = services
    opened = documents.new_document("class")
    path = tmp_path / "modelo.drawio"
    key = documents.save(opened.document, path, opened.document_key)
    assert not history.list(key)  # primeira gravação: não havia versão anterior
    opened.document.pages[0].name = "Renomeada"
    documents.save(opened.document, path, key)
    versions = history.list(key)
    assert len(versions) == 1 and versions[0].reason == "before_save"
    restored = history.restore(versions[0].id or 0)
    assert restored.pages[0].name == "Diagrama de Classes"
    assert [r.display_name for r in documents.recent_files()] == ["modelo.drawio"]


def test_history_prunes_old_versions(services: tuple[DocumentService, HistoryService, SettingsService]) -> None:
    documents, history, _ = services
    opened = documents.new_document()
    for _ in range(HistoryService.KEEP_PER_DOCUMENT + 5):
        history.snapshot(opened.document, opened.document_key, "autosave")
    assert len(history.list(opened.document_key)) == HistoryService.KEEP_PER_DOCUMENT


def test_restore_missing_snapshot(services: tuple[DocumentService, HistoryService, SettingsService]) -> None:
    _, history, _ = services
    with pytest.raises(SnapshotNotFoundError):
        history.restore(999)


def test_settings_defaults_and_values(services: tuple[DocumentService, HistoryService, SettingsService]) -> None:
    _, _, settings = services
    assert settings.theme() == "light"
    assert settings.flow_mode() is FlowMode.DIRECTED
    settings.set(SettingsService.THEME, "dark")
    settings.set(SettingsService.FLOW_MODE, "neighbors")
    assert settings.theme() == "dark"
    assert settings.flow_mode() is FlowMode.NEIGHBORS
