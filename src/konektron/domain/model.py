"""Modelo de domínio de um documento draw.io (mxfile → diagram → mxGraphModel → mxCell).

O modelo guarda todos os atributos desconhecidos para que um arquivo aberto e salvo
pelo Konektron SE continue idêntico no draw.io em tudo o que não foi editado.
"""

from __future__ import annotations

import copy
import itertools
import uuid
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from konektron.domain.exceptions import CellNotFoundError, InvalidDiagramError
from konektron.domain.style import Style


@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float

    def moved(self, dx: float, dy: float) -> Point:
        return Point(self.x + dx, self.y + dy)


@dataclass(frozen=True, slots=True)
class Rect:
    x: float
    y: float
    width: float
    height: float

    @property
    def center(self) -> Point:
        return Point(self.x + self.width / 2, self.y + self.height / 2)

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def bottom(self) -> float:
        return self.y + self.height


@dataclass(slots=True)
class Geometry:
    """``mxGeometry``. Para arestas, guarda pontos intermediários e pontas soltas."""

    x: float = 0.0
    y: float = 0.0
    width: float = 0.0
    height: float = 0.0
    relative: bool = False
    points: list[Point] = field(default_factory=list)
    source_point: Point | None = None
    target_point: Point | None = None
    offset: Point | None = None
    extra_attrs: dict[str, str] = field(default_factory=dict)
    extra_children: list[str] = field(default_factory=list)

    def rect(self) -> Rect:
        return Rect(self.x, self.y, self.width, self.height)


@dataclass(slots=True)
class Wrapper:
    """Elemento ``<UserObject>``/``<object>`` que envolve um mxCell com propriedades extras."""

    tag: str
    attrs: dict[str, str] = field(default_factory=dict)


@dataclass(eq=False, slots=True)
class Cell:
    """Uma célula do draw.io: camada, vértice (forma) ou aresta (ligação)."""

    id: str
    parent_id: str | None = None
    value: str = ""
    style: Style = field(default_factory=Style)
    vertex: bool = False
    edge: bool = False
    source_id: str | None = None
    target_id: str | None = None
    geometry: Geometry | None = None
    extra_attrs: dict[str, str] = field(default_factory=dict)
    extra_children: list[str] = field(default_factory=list)
    wrapper: Wrapper | None = None

    # ------------------------------------------------------------------ texto
    @property
    def label(self) -> str:
        if self.wrapper is not None:
            return self.wrapper.attrs.get("label", "")
        return self.value

    @label.setter
    def label(self, text: str) -> None:
        if self.wrapper is not None:
            self.wrapper.attrs["label"] = text
        else:
            self.value = text

    @property
    def is_html(self) -> bool:
        return self.style.flag("html")

    @property
    def connectable(self) -> bool:
        return self.extra_attrs.get("connectable", "1") != "0"


@dataclass(slots=True)
class PageState:
    """Memento de uma página (usado pelo desfazer/refazer)."""

    cells: list[Cell]


class DiagramPage:
    """Uma página (``<diagram>``) com seu ``mxGraphModel``.

    A ordem de ``cells`` é a ordem de desenho (z-order), como no draw.io.
    """

    def __init__(
        self,
        page_id: str,
        name: str,
        cells: Iterable[Cell] = (),
        model_attrs: dict[str, str] | None = None,
        diagram_attrs: dict[str, str] | None = None,
    ) -> None:
        self.id = page_id
        self.name = name
        self.model_attrs: dict[str, str] = dict(model_attrs or {})
        self.diagram_attrs: dict[str, str] = dict(diagram_attrs or {})
        self._cells: list[Cell] = []
        self._index: dict[str, Cell] = {}
        self._children: dict[str | None, list[Cell]] | None = None
        for cell in cells:
            self._append(cell)

    # ------------------------------------------------------------------ criação
    @classmethod
    def blank(cls, name: str) -> DiagramPage:
        page = cls(
            page_id=_new_id(),
            name=name,
            model_attrs={
                "dx": "1000",
                "dy": "700",
                "grid": "1",
                "gridSize": "10",
                "guides": "1",
                "tooltips": "1",
                "connect": "1",
                "arrows": "1",
                "fold": "1",
                "page": "1",
                "pageScale": "1",
                "pageWidth": "1169",
                "pageHeight": "827",
                "math": "0",
                "shadow": "0",
            },
        )
        page._append(Cell(id="0"))
        page._append(Cell(id="1", parent_id="0"))
        return page

    def _append(self, cell: Cell) -> None:
        if not cell.id:
            raise InvalidDiagramError("Célula sem id.")
        if cell.id in self._index:
            raise InvalidDiagramError(f"Id de célula duplicado: {cell.id}")
        self._cells.append(cell)
        self._index[cell.id] = cell
        self._children = None

    def invalidate(self) -> None:
        """Descarta caches (chame após alterar ``parent_id`` de uma célula)."""
        self._children = None

    # ------------------------------------------------------------------ consulta
    @property
    def cells(self) -> list[Cell]:
        return list(self._cells)

    def __iter__(self) -> Iterator[Cell]:
        return iter(self._cells)

    def __len__(self) -> int:
        return len(self._cells)

    def __contains__(self, cell_id: object) -> bool:
        return cell_id in self._index

    def get(self, cell_id: str) -> Cell:
        try:
            return self._index[cell_id]
        except KeyError as exc:
            raise CellNotFoundError(cell_id) from exc

    def find(self, cell_id: str | None) -> Cell | None:
        if cell_id is None:
            return None
        return self._index.get(cell_id)

    def index_of(self, cell_id: str) -> int:
        return self._cells.index(self.get(cell_id))

    def root_id(self) -> str | None:
        for cell in self._cells:
            if cell.parent_id is None:
                return cell.id
        return None

    def is_layer(self, cell: Cell) -> bool:
        return (
            not cell.vertex
            and not cell.edge
            and cell.parent_id is not None
            and cell.parent_id == self.root_id()
        )

    def default_layer_id(self) -> str:
        for cell in self._cells:
            if self.is_layer(cell):
                return cell.id
        raise InvalidDiagramError("A página não tem camada.")

    def vertices(self) -> list[Cell]:
        return [c for c in self._cells if c.vertex]

    def edges(self) -> list[Cell]:
        return [c for c in self._cells if c.edge]

    def is_empty(self) -> bool:
        return not any(c.vertex or c.edge for c in self._cells)

    def children_of(self, cell_id: str) -> list[Cell]:
        if self._children is None:
            index: dict[str | None, list[Cell]] = {}
            for cell in self._cells:
                index.setdefault(cell.parent_id, []).append(cell)
            self._children = index
        return list(self._children.get(cell_id, ()))

    def descendants(self, cell_id: str) -> list[Cell]:
        result: list[Cell] = []
        stack = [cell_id]
        while stack:
            current = stack.pop()
            for child in self.children_of(current):
                result.append(child)
                stack.append(child.id)
        return result

    def ancestors(self, cell_id: str) -> list[Cell]:
        result: list[Cell] = []
        cell = self.find(cell_id)
        seen: set[str] = set()
        while cell is not None and cell.parent_id is not None and cell.parent_id not in seen:
            seen.add(cell.parent_id)
            parent = self.find(cell.parent_id)
            if parent is None:
                break
            result.append(parent)
            cell = parent
        return result

    def edges_of(self, cell_id: str) -> list[Cell]:
        return [e for e in self._cells if e.edge and cell_id in (e.source_id, e.target_id)]

    def absolute_origin(self, cell: Cell) -> Point:
        """Origem absoluta do sistema de coordenadas dos filhos de ``cell``'s pai.

        No draw.io, filhos de um vértice (ex.: atributos de uma classe) usam
        coordenadas relativas ao pai.
        """
        x = y = 0.0
        for ancestor in self.ancestors(cell.id):
            if ancestor.vertex and ancestor.geometry is not None:
                x += ancestor.geometry.x
                y += ancestor.geometry.y
        return Point(x, y)

    def absolute_rect(self, cell: Cell) -> Rect:
        geo = cell.geometry or Geometry()
        origin = self.absolute_origin(cell)
        return Rect(origin.x + geo.x, origin.y + geo.y, geo.width, geo.height)

    # ------------------------------------------------------------------ edição
    def new_id(self) -> str:
        while True:
            candidate = _new_id()
            if candidate not in self._index:
                return candidate

    def add(self, cell: Cell, index: int | None = None) -> None:
        if cell.parent_id is not None and cell.parent_id not in self._index:
            raise InvalidDiagramError(f"Pai inexistente: {cell.parent_id}")
        if cell.id in self._index:
            raise InvalidDiagramError(f"Id de célula duplicado: {cell.id}")
        if index is None:
            self._cells.append(cell)
        else:
            self._cells.insert(index, cell)
        self._index[cell.id] = cell
        self._children = None

    def remove(self, cell_ids: Iterable[str]) -> list[Cell]:
        """Remove células, seus descendentes e as arestas ligadas a elas."""
        doomed: set[str] = set()
        for cell_id in cell_ids:
            if cell_id not in self._index:
                continue
            doomed.add(cell_id)
            doomed.update(c.id for c in self.descendants(cell_id))
        changed = True
        while changed:
            changed = False
            for cell in self._cells:
                if cell.id in doomed:
                    continue
                if cell.edge and (cell.source_id in doomed or cell.target_id in doomed):
                    doomed.add(cell.id)
                    doomed.update(c.id for c in self.descendants(cell.id))
                    changed = True
        removed = [c for c in self._cells if c.id in doomed]
        self._cells = [c for c in self._cells if c.id not in doomed]
        for cell in removed:
            del self._index[cell.id]
        self._children = None
        return removed

    def bring_to_front(self, cell_ids: Iterable[str]) -> None:
        ids = set(cell_ids)
        moving = [c for c in self._cells if c.id in ids]
        self._cells = [c for c in self._cells if c.id not in ids] + moving
        self._children = None

    def send_to_back(self, cell_ids: Iterable[str]) -> None:
        ids = set(cell_ids)
        moving = [c for c in self._cells if c.id in ids]
        rest = [c for c in self._cells if c.id not in ids]
        # Mantém raiz e camadas no início.
        head = [c for c in rest if c.parent_id is None or self.is_layer(c)]
        tail = [c for c in rest if c not in head]
        self._cells = head + moving + tail
        self._children = None

    # ------------------------------------------------------------------ memento
    def snapshot(self) -> PageState:
        return PageState(cells=copy.deepcopy(self._cells))

    def restore(self, state: PageState) -> None:
        cells = copy.deepcopy(state.cells)
        self._cells = cells
        self._index = {c.id: c for c in cells}
        self._children = None

    def bounds(self) -> Rect | None:
        rects = [self.absolute_rect(c) for c in self._cells if c.vertex and c.geometry]
        if not rects:
            return None
        left = min(r.x for r in rects)
        top = min(r.y for r in rects)
        right = max(r.right for r in rects)
        bottom = max(r.bottom for r in rects)
        return Rect(left, top, right - left, bottom - top)


class DiagramDocument:
    """Um arquivo draw.io (``<mxfile>``) com uma ou mais páginas."""

    def __init__(self, pages: Iterable[DiagramPage], file_attrs: dict[str, str] | None = None) -> None:
        self.pages: list[DiagramPage] = list(pages)
        if not self.pages:
            raise InvalidDiagramError("O documento precisa de ao menos uma página.")
        self.file_attrs: dict[str, str] = dict(file_attrs or {})

    @classmethod
    def blank(cls, page_name: str = "Página-1") -> DiagramDocument:
        return cls([DiagramPage.blank(page_name)])

    def add_page(self, name: str | None = None) -> DiagramPage:
        existing = {p.name for p in self.pages}
        if name is None:
            for n in itertools.count(len(self.pages) + 1):
                name = f"Página-{n}"
                if name not in existing:
                    break
        page = DiagramPage.blank(name or "Página")
        self.pages.append(page)
        return page

    def remove_page(self, index: int) -> DiagramPage:
        if len(self.pages) == 1:
            raise InvalidDiagramError("O documento precisa de ao menos uma página.")
        return self.pages.pop(index)


def _new_id() -> str:
    # Mesmo estilo de id curto usado pelo draw.io (20 caracteres).
    return uuid.uuid4().hex[:20]
