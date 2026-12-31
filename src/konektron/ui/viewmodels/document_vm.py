"""ViewModel do documento aberto (MVVM): estado, edição com desfazer/refazer e fluxo."""

from __future__ import annotations

import copy
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QUndoCommand, QUndoGroup, QUndoStack

from konektron.application.services import OpenedDocument
from konektron.domain.exceptions import KonektronError
from konektron.domain.flow import FlowAnalyzer, FlowLink, FlowMode, FlowResult, is_compartment_owner
from konektron.domain.layout import apply_stack_layout, is_stack_container
from konektron.domain.model import Cell, DiagramDocument, DiagramPage, PageState, Point
from konektron.domain.stencil import is_stencil, rotated
from konektron.domain.style import Style
from konektron.domain.uml_catalog import PaletteEntry, UmlCatalog
from konektron.ui.canvas.labels import plain_text

T = TypeVar("T")
EDGE_TYPE_KEYS = ("endArrow", "endFill", "endSize", "startArrow", "startFill", "startSize", "dashed")


def _new_undo_stack() -> QUndoStack:
    stack = QUndoStack()
    stack.setUndoLimit(200)
    return stack


@dataclass(eq=False, slots=True)
class DocumentSession:
    """Um documento aberto (uma aba), com a própria página, seleção e histórico de desfazer."""

    document: DiagramDocument | None = None
    path: Path | None = None
    document_key: str = ""
    read_only_format: bool = False
    extra_dirty: bool = False  # mudanças fora do desfazer (ex.: páginas)
    untitled_number: int = 1
    page_index: int = 0
    selection: list[str] = field(default_factory=list)
    undo_stack: QUndoStack = field(default_factory=_new_undo_stack)

    @property
    def is_dirty(self) -> bool:
        return self.document is not None and (not self.undo_stack.isClean() or self.extra_dirty)

    @property
    def display_name(self) -> str:
        if self.path is not None:
            return self.path.name
        return "Sem título" if self.untitled_number == 1 else f"Sem título {self.untitled_number}"


def _same_path(a: Path, b: Path) -> bool:
    return os.path.normcase(a.resolve()) == os.path.normcase(b.resolve())


class PageEditCommand(QUndoCommand):
    """Memento de uma página: guarda o estado antes e depois da edição."""

    def __init__(
        self,
        vm: DocumentViewModel,
        page_index: int,
        before: PageState,
        after: PageState,
        text: str,
        selection_before: list[str],
        selection_after: list[str],
    ) -> None:
        super().__init__(text)
        self._vm = vm
        self._page_index = page_index
        self._before = before
        self._after = after
        self._sel_before = selection_before
        self._sel_after = selection_after
        self._first = True

    def redo(self) -> None:
        if self._first:  # a edição já foi aplicada ao executar
            self._first = False
            return
        self._vm.apply_state(self._page_index, self._after, self._sel_after)

    def undo(self) -> None:
        self._vm.apply_state(self._page_index, self._before, self._sel_before)


class DocumentViewModel(QObject):
    """Documentos abertos; as propriedades e a edição valem para o documento ativo (``session``)."""

    documentReplaced = Signal()
    sessionsChanged = Signal()  # abriu, fechou, trocou ou renomeou um documento
    pagesChanged = Signal()
    currentPageChanged = Signal(int)
    modelChanged = Signal()
    selectionChanged = Signal(list)
    flowChanged = Signal(object)  # FlowResult | None
    dirtyChanged = Signal(bool)
    message = Signal(str, str)  # texto, tipo: info | success | error
    connectEntryChanged = Signal(object)  # PaletteEntry | None

    def __init__(self, catalog: UmlCatalog, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.catalog = catalog
        self.sessions: list[DocumentSession] = []
        self.session = DocumentSession()  # vazia enquanto não há documento aberto
        self.undo_group = QUndoGroup(self)
        self.undo_group.cleanChanged.connect(lambda _clean: self.dirtyChanged.emit(self.is_dirty))
        self.flow_mode = FlowMode.DIRECTED
        self.flow_enabled = True
        self.flow: FlowResult | None = None
        self.connect_entry: PaletteEntry | None = None
        self._analyzer: FlowAnalyzer | None = None

    # ================================================================== estado
    @property
    def document(self) -> DiagramDocument | None:
        return self.session.document

    @property
    def path(self) -> Path | None:
        return self.session.path

    @property
    def document_key(self) -> str:
        return self.session.document_key

    @property
    def read_only_format(self) -> bool:
        return self.session.read_only_format

    @property
    def undo_stack(self) -> QUndoStack:
        return self.session.undo_stack

    @property
    def page_index(self) -> int:
        return self.session.page_index

    @page_index.setter
    def page_index(self, index: int) -> None:
        self.session.page_index = index

    @property
    def selection(self) -> list[str]:
        return self.session.selection

    @selection.setter
    def selection(self, ids: list[str]) -> None:
        self.session.selection = ids

    @property
    def has_document(self) -> bool:
        return self.document is not None

    @property
    def page(self) -> DiagramPage | None:
        if self.document is None:
            return None
        return self.document.pages[self.page_index]

    @property
    def is_dirty(self) -> bool:
        return self.session.is_dirty

    @property
    def display_name(self) -> str:
        return self.session.display_name

    def load(self, opened: OpenedDocument, *, dirty: bool = False, activate: bool = True) -> DocumentSession:
        """Abre o documento em uma nova aba."""
        session = DocumentSession(opened.document, opened.path, opened.document_key, opened.read_only_format, dirty)
        if session.path is None:
            used = {s.untitled_number for s in self.sessions if s.path is None}
            session.untitled_number = next(n for n in range(1, len(used) + 2) if n not in used)
        self.sessions.append(session)
        self.undo_group.addStack(session.undo_stack)
        if activate:
            self.activate(session)
        else:
            self.sessionsChanged.emit()
        return session

    def activate(self, session: DocumentSession) -> None:
        """Mostra outro documento aberto, com a página e a seleção em que ele estava."""
        if session is self.session or session not in self.sessions:
            return
        self.cancel_connect()
        self.session = session
        self.undo_group.setActiveStack(session.undo_stack)
        self._refresh_all()

    def session_for(self, path: Path) -> DocumentSession | None:
        return next((s for s in self.sessions if s.path is not None and _same_path(s.path, path)), None)

    def _refresh_all(self) -> None:
        selection = list(self.selection)
        self.selection = []
        self.flow = None
        self._analyzer = None
        self.documentReplaced.emit()
        self.pagesChanged.emit()
        self.currentPageChanged.emit(self.page_index)
        self.modelChanged.emit()
        self.select(selection)
        self.dirtyChanged.emit(self.is_dirty)
        self.sessionsChanged.emit()

    def close_document(self) -> None:
        """Fecha o documento ativo e mostra o vizinho, se houver."""
        if self.session not in self.sessions:
            return
        closed = self.session
        index = self.sessions.index(closed)
        self.sessions.remove(closed)
        if self.sessions:
            self.activate(self.sessions[min(index, len(self.sessions) - 1)])
            self.undo_group.removeStack(closed.undo_stack)
            return
        self.cancel_connect()
        self.session = DocumentSession()
        self.undo_group.removeStack(closed.undo_stack)
        self.flow = None
        self._analyzer = None
        self.documentReplaced.emit()
        self.dirtyChanged.emit(False)
        self.sessionsChanged.emit()

    def replace_content(self, document: DiagramDocument) -> None:
        """Troca o conteúdo (ex.: restaurar versão) mantendo caminho e chave."""
        self.cancel_connect()
        self.session.document = document
        self.session.page_index = 0
        self.session.selection = []
        self.session.undo_stack.clear()
        self.session.extra_dirty = True
        self._refresh_all()

    def mark_saved(self, path: Path, document_key: str, session: DocumentSession | None = None,
                   *, clean: bool = True) -> None:
        """``clean=False``: houve edição durante o salvamento; o documento continua modificado."""
        session = session or self.session
        session.path = path
        session.document_key = document_key
        session.read_only_format = False
        if clean:
            session.extra_dirty = False
            session.undo_stack.setClean()
        self.dirtyChanged.emit(self.is_dirty)
        self.sessionsChanged.emit()

    def _touch(self) -> None:
        self.session.extra_dirty = True
        self.dirtyChanged.emit(True)

    # ================================================================== páginas
    def set_page_index(self, index: int) -> None:
        if self.document is None or not 0 <= index < len(self.document.pages) or index == self.page_index:
            return
        self.cancel_connect()
        self.page_index = index
        self.selection = []
        self._analyzer = None
        self.currentPageChanged.emit(index)
        self.modelChanged.emit()
        self.select([])

    def add_page(self, name: str | None = None) -> None:
        if self.document is None:
            return
        self.document.add_page(name)
        self.undo_stack.clear()  # o histórico de edição é por página
        self._touch()
        self.pagesChanged.emit()
        self.set_page_index(len(self.document.pages) - 1)

    def rename_page(self, index: int, name: str) -> None:
        if self.document is None or not name.strip():
            return
        self.document.pages[index].name = name.strip()
        self._touch()
        self.pagesChanged.emit()

    def remove_page(self, index: int) -> None:
        if self.document is None:
            return
        try:
            self.document.remove_page(index)
        except KonektronError as exc:
            self.message.emit(str(exc), "error")
            return
        self.undo_stack.clear()
        self._touch()
        self.page_index = min(self.page_index, len(self.document.pages) - 1)
        self.pagesChanged.emit()
        self.currentPageChanged.emit(self.page_index)
        self._analyzer = None
        self.modelChanged.emit()
        self.select([])

    # ================================================================== seleção e fluxo
    def select(self, ids: list[str]) -> None:
        page = self.page
        self.selection = [i for i in ids if page is not None and i in page]
        self.selectionChanged.emit(list(self.selection))
        self._recompute_flow()

    def set_flow_mode(self, mode: FlowMode) -> None:
        self.flow_mode = mode
        self._recompute_flow()

    def set_flow_enabled(self, enabled: bool) -> None:
        self.flow_enabled = enabled
        self._recompute_flow()

    def analyzer(self) -> FlowAnalyzer | None:
        if self.page is None:
            return None
        if self._analyzer is None:
            self._analyzer = FlowAnalyzer(self.page)
        return self._analyzer

    def _recompute_flow(self) -> None:
        analyzer = self.analyzer()
        if not self.flow_enabled or analyzer is None or not self.selection:
            self.flow = None
            self.flowChanged.emit(None)
            return
        results = [analyzer.analyze(cell_id, self.flow_mode) for cell_id in self.selection[:50]]
        first = results[0]
        if len(results) == 1:
            self.flow = first
        else:
            links: dict[str, FlowLink] = {}
            for result in results:
                for link in result.links:
                    links.setdefault(link.edge_id, link)
            self.flow = FlowResult(
                focus_id=first.focus_id,
                focus_unit=first.focus_unit,
                unit_ids=frozenset().union(*(r.unit_ids for r in results)),
                vertex_ids=frozenset().union(*(r.vertex_ids for r in results)),
                edge_ids=frozenset().union(*(r.edge_ids for r in results)),
                label_ids=frozenset().union(*(r.label_ids for r in results)),
                links=tuple(links.values()),
            )
        self.flowChanged.emit(self.flow)

    # ================================================================== edição (com desfazer)
    def edit(self, text: str, change: Callable[[DiagramPage], T], select_after: list[str] | None = None) -> T | None:
        page = self.page
        if page is None:
            return None
        before = page.snapshot()
        selection_before = list(self.selection)
        try:
            result = change(page)
        except KonektronError as exc:
            page.restore(before)
            self.message.emit(str(exc), "error")
            return None
        selection_after = select_after if select_after is not None else [i for i in selection_before if i in page]
        self.undo_stack.push(
            PageEditCommand(self, self.page_index, before, page.snapshot(), text, selection_before, selection_after)
        )
        self._analyzer = None
        self.modelChanged.emit()
        self.select(selection_after)
        return result

    def apply_state(self, page_index: int, state: PageState, selection: list[str]) -> None:
        if self.document is None or not 0 <= page_index < len(self.document.pages):
            return
        self.document.pages[page_index].restore(state)
        if page_index != self.page_index:
            self.page_index = page_index
            self.currentPageChanged.emit(page_index)
        self._analyzer = None
        self.modelChanged.emit()
        self.select(selection)

    # ------------------------------------------------------------------ criação
    def add_entry(self, key: str, x: float, y: float) -> None:
        entry = self.catalog.get(key)
        if entry.is_edge:
            self.begin_connect(key)
            return

        def change(page: DiagramPage) -> list[Cell]:
            return self.catalog.instantiate(key, page, round(x - entry.width / 2), round(y - max(entry.height, 40) / 2))

        cells = self.edit(f"Adicionar {entry.title}", change)
        if cells:
            self.select([cells[0].id])

    def begin_connect(self, key: str) -> None:
        self.connect_entry = self.catalog.get(key)
        self.connectEntryChanged.emit(self.connect_entry)

    def cancel_connect(self) -> None:
        if self.connect_entry is not None:
            self.connect_entry = None
            self.connectEntryChanged.emit(None)

    def connect(self, source_id: str, target_id: str, ports: dict[str, str] | None = None) -> None:
        """Liga dois elementos; ``ports`` fixa os pinos (``exitX``, ``entryX``…) nos circuitos."""
        entry = self.connect_entry or self.catalog.get("rel.association")
        self.cancel_connect()

        def change(page: DiagramPage) -> Cell:
            created = self.catalog.create_edge(entry.key, page, source_id, target_id)
            created.style = created.style.with_values(dict(ports or {}))
            return created

        edge = self.edit(f"Ligar ({entry.title})", change)
        if edge is not None:
            self.select([edge.id])

    # ------------------------------------------------------------------ geometria
    def move(self, deltas: dict[str, tuple[float, float]]) -> None:
        def change(page: DiagramPage) -> None:
            moved: set[str] = set()
            for cell_id, (dx, dy) in deltas.items():
                cell = page.find(cell_id)
                if cell is None or cell.geometry is None:
                    continue
                cell.geometry.x += dx
                cell.geometry.y += dy
                moved.add(cell_id)
                moved.update(c.id for c in page.descendants(cell_id))
            # Ligações entre elementos movidos levam junto seus pontos intermediários.
            any_delta = next(iter(deltas.values()), (0.0, 0.0))
            for edge in page.edges():
                if edge.geometry is None or edge.parent_id in moved:
                    continue
                ends = [e for e in (edge.source_id, edge.target_id) if e]
                if ends and all(e in moved for e in ends):
                    dx, dy = deltas.get(edge.source_id or "", deltas.get(edge.target_id or "", any_delta))
                    g = edge.geometry
                    g.points = [p.moved(dx, dy) for p in g.points]
                    g.source_point = g.source_point.moved(dx, dy) if g.source_point else None
                    g.target_point = g.target_point.moved(dx, dy) if g.target_point else None

        self.edit("Mover", change)

    def resize(self, cell_id: str, x: float, y: float, width: float, height: float) -> None:
        def change(page: DiagramPage) -> None:
            cell = page.get(cell_id)
            if cell.geometry is None:
                return
            origin = page.absolute_origin(cell)
            parent = page.find(cell.parent_id)
            if parent is not None and is_stack_container(parent):
                cell.geometry.height = round(height)
                apply_stack_layout(page, parent.id)
                return
            cell.geometry.x = round(x - origin.x, 2)
            cell.geometry.y = round(y - origin.y, 2)
            cell.geometry.width = round(width, 2)
            cell.geometry.height = round(height, 2)
            if is_stack_container(cell):
                apply_stack_layout(page, cell.id)

        self.edit("Redimensionar", change)

    def can_rotate(self, ids: list[str]) -> bool:
        return any(c is not None and is_stencil(c.style.get("shape")) for c in map(self.cell, ids))

    def rotate(self, ids: list[str]) -> None:
        """Gira os símbolos de circuito 90° no sentido horário, em torno do centro."""
        def change(page: DiagramPage) -> None:
            for cell_id in ids:
                cell = page.find(cell_id)
                if cell is None or cell.geometry is None or not is_stencil(cell.style.get("shape")):
                    continue
                g = cell.geometry
                g.x += (g.width - g.height) / 2
                g.y += (g.height - g.width) / 2
                g.width, g.height = g.height, g.width
                cell.style = rotated(cell.style)

        self.edit("Girar 90°", change)

    def set_geometry(self, cell_id: str, x: float, y: float, width: float, height: float) -> None:
        def change(page: DiagramPage) -> None:
            cell = page.get(cell_id)
            if cell.geometry is None:
                return
            cell.geometry.x, cell.geometry.y = x, y
            cell.geometry.width, cell.geometry.height = max(width, 1), max(height, 1)
            if is_stack_container(cell):
                apply_stack_layout(page, cell.id)
            parent = page.find(cell.parent_id)
            if parent is not None and is_stack_container(parent):
                apply_stack_layout(page, parent.id)

        self.edit("Alterar posição e tamanho", change)

    # ------------------------------------------------------------------ texto e estilo
    def set_label(self, cell_id: str, text: str) -> None:
        def change(page: DiagramPage) -> None:
            page.get(cell_id).label = text

        self.edit("Editar texto", change)

    def set_style_values(self, ids: list[str], changes: dict[str, str | None], text: str = "Alterar estilo") -> None:
        def change(page: DiagramPage) -> None:
            for cell_id in ids:
                cell = page.find(cell_id)
                if cell is None:
                    continue
                cell.style = cell.style.with_values(changes)
                if is_stack_container(cell):
                    apply_stack_layout(page, cell.id)

        self.edit(text, change)

    def set_style_text(self, cell_id: str, style_text: str) -> None:
        def change(page: DiagramPage) -> None:
            cell = page.get(cell_id)
            cell.style = Style.parse(style_text)
            if is_stack_container(cell):
                apply_stack_layout(page, cell.id)

        self.edit("Editar estilo", change)

    def change_edge_type(self, ids: list[str], key: str) -> None:
        entry = self.catalog.get(key)
        entry_style = Style.parse(entry.style)

        def change(page: DiagramPage) -> None:
            for cell_id in ids:
                cell = page.find(cell_id)
                if cell is None or not cell.edge:
                    continue
                style = cell.style.with_values({k: None for k in EDGE_TYPE_KEYS})
                for k in EDGE_TYPE_KEYS:
                    value = entry_style.get(k)
                    if value is not None:
                        style = style.with_value(k, value)
                cell.style = style
                if entry.value and not cell.label:
                    cell.label = entry.value

        self.edit(f"Tipo de ligação: {entry.title}", change)

    def reverse_edges(self, ids: list[str]) -> None:
        def change(page: DiagramPage) -> None:
            for cell_id in ids:
                cell = page.find(cell_id)
                if cell is None or not cell.edge:
                    continue
                cell.source_id, cell.target_id = cell.target_id, cell.source_id
                if cell.geometry is not None:
                    g = cell.geometry
                    g.source_point, g.target_point = g.target_point, g.source_point
                    g.points = list(reversed(g.points))
                style = cell.style
                swapped: dict[str, str | None] = {}
                for a, b in (("exitX", "entryX"), ("exitY", "entryY"), ("exitDx", "entryDx"), ("exitDy", "entryDy"),
                             ("exitPerimeter", "entryPerimeter")):
                    swapped[a], swapped[b] = style.get(b), style.get(a)
                cell.style = style.with_values(swapped)

        self.edit("Inverter direção", change)

    # ------------------------------------------------------------------ estrutura
    def delete(self, ids: list[str]) -> None:
        if not ids:
            return

        def change(page: DiagramPage) -> None:
            parents = {page.get(i).parent_id for i in ids if i in page}
            page.remove(ids)
            for parent_id in parents:
                parent = page.find(parent_id)
                if parent is not None and is_stack_container(parent):
                    apply_stack_layout(page, parent.id)

        self.edit("Excluir", change, select_after=[])

    def duplicate(self, ids: list[str]) -> None:
        if not ids:
            return

        def change(page: DiagramPage) -> list[str]:
            chosen: set[str] = set()
            for cell_id in ids:
                cell = page.find(cell_id)
                if cell is None or cell.edge:
                    continue
                parent = page.find(cell.parent_id)
                if parent is not None and parent.vertex and is_compartment_owner(parent):
                    cell = parent  # duplicar um atributo duplica a classe
                chosen.add(cell.id)
                chosen.update(c.id for c in page.descendants(cell.id))
            for edge in page.edges():
                if edge.source_id in chosen and edge.target_id in chosen:
                    chosen.add(edge.id)
                    chosen.update(c.id for c in page.descendants(edge.id))
            mapping = {old: page.new_id() for old in chosen}
            # garante ids únicos também entre si
            seen: set[str] = set()
            for old in list(mapping):
                while mapping[old] in seen:
                    mapping[old] = page.new_id()
                seen.add(mapping[old])
            top_level: list[str] = []
            for cell in page.cells:
                if cell.id not in chosen:
                    continue
                clone = copy.deepcopy(cell)
                clone.id = mapping[cell.id]
                if cell.parent_id in mapping:
                    clone.parent_id = mapping[cell.parent_id]
                elif clone.geometry is not None:
                    if not clone.geometry.relative:
                        clone.geometry.x += 20
                        clone.geometry.y += 20
                    if clone.edge:
                        g = clone.geometry
                        g.points = [p.moved(20, 20) for p in g.points]
                    top_level.append(clone.id)
                clone.source_id = mapping.get(cell.source_id or "", cell.source_id)
                clone.target_id = mapping.get(cell.target_id or "", cell.target_id)
                page.add(clone)
            return [i for i in top_level if not page.get(i).edge]

        new_ids = self.edit("Duplicar", change)
        if new_ids:
            self.select(new_ids)

    def add_member(self, cell_id: str, *, operation: bool) -> None:
        page = self.page
        if page is None:
            return
        cell = page.find(cell_id)
        if cell is not None and not is_stack_container(cell):
            parent = page.find(cell.parent_id)
            if parent is not None and is_stack_container(parent):
                cell_id = parent.id
        text = "+ metodo(): void" if operation else "+ atributo: Tipo"
        row = self.edit(
            "Adicionar método" if operation else "Adicionar atributo",
            lambda p: self.catalog.add_member(p, cell_id, text, operation=operation),
        )
        if row is not None:
            self.select([row.id])

    def bring_to_front(self, ids: list[str]) -> None:
        self.edit("Trazer para frente", lambda page: page.bring_to_front(ids))

    def send_to_back(self, ids: list[str]) -> None:
        self.edit("Enviar para trás", lambda page: page.send_to_back(ids))

    def select_all(self) -> None:
        page = self.page
        if page is not None:
            self.select([c.id for c in page if c.vertex or c.edge])

    # ================================================================== consultas
    def cell(self, cell_id: str) -> Cell | None:
        page = self.page
        return page.find(cell_id) if page else None

    def text_of(self, cell_id: str) -> str:
        cell = self.cell(cell_id)
        if cell is None:
            return ""
        return plain_text(cell.label, cell.is_html)

    def describe(self, cell_id: str | None) -> str:
        if not cell_id:
            return "(solto)"
        text = self.text_of(cell_id).replace("\n", " ").strip()
        if text:
            return text[:60]
        cell = self.cell(cell_id)
        return f"[{self.catalog.shape_name(cell.style)}]" if cell else cell_id

    def find(self, text: str) -> list[str]:
        page = self.page
        needle = text.strip().lower()
        if page is None or not needle:
            return []
        return [c.id for c in page if (c.vertex or c.edge) and needle in plain_text(c.label, c.is_html).lower()]

    def point_center(self) -> Point:
        page = self.page
        bounds = page.bounds() if page else None
        if bounds is None:
            return Point(400, 300)
        return Point(bounds.center.x, bounds.bottom + 80)
