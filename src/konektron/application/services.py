"""Casos de uso do Konektron SE. As transações são controladas aqui."""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from konektron.domain.catalog import PalettePackage
from konektron.domain.exceptions import SnapshotNotFoundError
from konektron.domain.flow import FlowMode
from konektron.domain.model import DiagramDocument
from konektron.domain.repositories import RecentFile, Snapshot, UnitOfWork
from konektron.domain.uml_catalog import UmlCatalog

log = logging.getLogger(__name__)

Clock = Callable[[], datetime]
UowFactory = Callable[[], UnitOfWork]


def utc_now() -> datetime:
    return datetime.now(UTC)


class DiagramCodec(Protocol):
    def read(self, path: Path) -> DiagramDocument: ...
    def write(self, document: DiagramDocument, path: Path) -> None: ...
    def dumps(self, document: DiagramDocument) -> str: ...
    def loads(self, text: str) -> DiagramDocument: ...


@dataclass(frozen=True, slots=True)
class OpenedDocument:
    document: DiagramDocument
    path: Path | None
    document_key: str
    read_only_format: bool = False  # ex.: .drawio.svg → "Salvar como" .drawio


def document_key_for(path: Path | None) -> str:
    return str(path.resolve()) if path is not None else f"untitled:{uuid.uuid4().hex}"


class DocumentService:
    """Abrir, criar e salvar diagramas; registrar arquivos recentes."""

    RECENT_LIMIT = 15

    def __init__(
        self,
        codec: DiagramCodec,
        uow_factory: UowFactory,
        history: HistoryService,
        catalog: UmlCatalog,
        clock: Clock = utc_now,
    ) -> None:
        self._codec = codec
        self._uow = uow_factory
        self._history = history
        self._catalog = catalog
        self._clock = clock

    def new_document(self, diagram_type_key: str | None = None) -> OpenedDocument:
        name = "Página-1"
        if diagram_type_key:
            name = self._catalog.diagram_type(diagram_type_key).title
        document = DiagramDocument.blank(name)
        return OpenedDocument(document, None, document_key_for(None))

    def from_text(self, text: str) -> OpenedDocument:
        """Abre um diagrama a partir de texto (ex.: o exemplo embutido) como documento sem título."""
        return OpenedDocument(self._codec.loads(text), None, document_key_for(None))

    def open(self, path: Path) -> OpenedDocument:
        document = self._codec.read(path)
        self._remember(path)
        log.info("Arquivo aberto: %s (%d páginas)", path, len(document.pages))
        read_only = path.name.lower().endswith(".svg")
        return OpenedDocument(document, path, document_key_for(path), read_only)

    def open_many(self, paths: list[Path]) -> tuple[list[OpenedDocument], list[tuple[Path, Exception]]]:
        """Abre vários arquivos. Um arquivo com problema não impede os outros de abrir."""
        opened: list[OpenedDocument] = []
        failures: list[tuple[Path, Exception]] = []
        for path in paths:
            try:
                opened.append(self.open(path))
            except Exception as exc:  # noqa: BLE001 - informado ao usuário junto com os demais
                log.warning("Não foi possível abrir %s", path, exc_info=True)
                failures.append((path, exc))
        return opened, failures

    def save(self, document: DiagramDocument, path: Path, document_key: str) -> str:
        """Salva o documento. Antes de sobrescrever, guarda a versão anterior no histórico.

        Retorna a nova chave do documento (muda quando um documento novo ganha um caminho).
        """
        new_key = document_key_for(path)
        if path.exists():
            try:
                previous = self._codec.read(path)
                self._history.snapshot(previous, new_key, reason="before_save")
            except Exception:  # noqa: BLE001 - o histórico nunca impede o salvamento
                log.warning("Não foi possível guardar a versão anterior de %s", path, exc_info=True)
        self._codec.write(document, path)
        self._remember(path)
        log.info("Arquivo salvo: %s", path)
        return new_key

    def recent_files(self) -> list[RecentFile]:
        with self._uow() as uow:
            return uow.recent_files.list(self.RECENT_LIMIT)

    def forget_recent(self, path: str) -> None:
        with self._uow() as uow:
            uow.recent_files.remove(path)
            uow.commit()

    def _remember(self, path: Path) -> None:
        with self._uow() as uow:
            uow.recent_files.touch(str(path.resolve()), path.name, self._clock())
            uow.commit()


class HistoryService:
    """Histórico local de versões dos diagramas (guardado no banco)."""

    KEEP_PER_DOCUMENT = 30

    def __init__(self, codec: DiagramCodec, uow_factory: UowFactory, clock: Clock = utc_now) -> None:
        self._codec = codec
        self._uow = uow_factory
        self._clock = clock

    def snapshot(self, document: DiagramDocument, document_key: str, reason: str, label: str = "") -> int:
        content = self._codec.dumps(document)
        with self._uow() as uow:
            snapshot_id = uow.snapshots.add(
                Snapshot(
                    id=None,
                    document_key=document_key,
                    content=content,
                    reason=reason,
                    created_at=self._clock(),
                    page_count=len(document.pages),
                    label=label,
                )
            )
            uow.snapshots.prune(document_key, self.KEEP_PER_DOCUMENT)
            uow.commit()
        return snapshot_id

    def list(self, document_key: str) -> list[Snapshot]:
        with self._uow() as uow:
            return uow.snapshots.list_for(document_key, self.KEEP_PER_DOCUMENT)

    def restore(self, snapshot_id: int) -> DiagramDocument:
        with self._uow() as uow:
            snapshot = uow.snapshots.get(snapshot_id)
        if snapshot is None:
            raise SnapshotNotFoundError(snapshot_id)
        return self._codec.loads(snapshot.content)


class SettingsService:
    """Preferências do usuário (tema, modo de fluxo, janela)."""

    THEME = "ui.theme"
    FLOW_MODE = "ui.flow_mode"
    FLOW_ENABLED = "ui.flow_enabled"
    WINDOW_GEOMETRY = "ui.window_geometry"
    WINDOW_STATE = "ui.window_state"
    LAST_DIR = "ui.last_dir"

    def __init__(self, uow_factory: UowFactory) -> None:
        self._uow = uow_factory

    def get(self, key: str, default: str = "") -> str:
        with self._uow() as uow:
            value = uow.settings.get(key)
        return default if value is None else value

    def set(self, key: str, value: str) -> None:
        with self._uow() as uow:
            uow.settings.set(key, value)
            uow.commit()

    def theme(self) -> str:
        value = self.get(self.THEME, "light")
        return value if value in ("light", "dark") else "light"

    def flow_mode(self) -> FlowMode:
        try:
            return FlowMode(self.get(self.FLOW_MODE, FlowMode.DIRECTED.value))
        except ValueError:
            return FlowMode.DIRECTED

    def flow_enabled(self) -> bool:
        return self.get(self.FLOW_ENABLED, "1") == "1"


class PackageStore(Protocol):
    def read(self, path: Path) -> PalettePackage: ...
    def save(self, package: PalettePackage, source: Path) -> None: ...
    def installed(self) -> list[Path]: ...


class PackageService:
    """Importa pacotes de elementos (XML) e os recarrega ao abrir o app."""

    def __init__(self, catalog: UmlCatalog, store: PackageStore) -> None:
        self._catalog = catalog
        self._store = store

    def load_installed(self) -> list[Path]:
        """Carrega os pacotes já importados. Retorna os que não puderam ser lidos."""
        failures: list[Path] = []
        for path in self._store.installed():
            try:
                self._catalog.install(self._store.read(path))
            except Exception:  # noqa: BLE001 - um pacote com problema não impede o app de abrir
                log.warning("Não foi possível carregar o pacote %s", path, exc_info=True)
                failures.append(path)
        return failures

    def read(self, path: Path) -> PalettePackage:
        return self._store.read(path)

    def is_installed(self, package: PalettePackage) -> bool:
        return self._catalog.has_package(package.id)

    def install(self, package: PalettePackage, source: Path) -> None:
        self._store.save(package, source)
        self._catalog.install(package)
        log.info("Pacote importado: %s (%d elementos)", package.id, len(package.entries))


class BackupService:
    """Cópia de segurança do banco local (modo SQLite usa ``VACUUM INTO``)."""

    def __init__(self, backup_fn: Callable[[Path], None] | None) -> None:
        self._backup = backup_fn

    @property
    def available(self) -> bool:
        return self._backup is not None

    def backup(self, destination: Path) -> Path:
        if self._backup is None:
            raise NotImplementedError("No modo PostgreSQL, use o pg_dump para fazer backup.")
        if destination.exists():
            destination.unlink()
        self._backup(destination)
        log.info("Backup do banco criado em %s", destination)
        return destination
