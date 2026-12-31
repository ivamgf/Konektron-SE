"""Análise do fluxo de conexões de um elemento selecionado.

Regras:
* Os nós do grafo são "unidades selecionáveis": um atributo/método de uma classe
  (filho de um contêiner com ``childLayout=stackLayout``) pertence à classe.
* Arestas ligadas a qualquer parte da unidade contam como ligadas à unidade.
* O resultado traz os vértices e arestas que devem ficar em destaque; todo o resto
  é exibido como desabilitado pela interface.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import Enum

from konektron.domain.model import Cell, DiagramPage

_COMPARTMENT_LAYOUTS = frozenset({"stackLayout", "tableLayout"})
_COMPARTMENT_SHAPES = frozenset({"table", "tableRow", "partialRectangle"})


def is_compartment_owner(cell: Cell) -> bool:
    """Contêiner cujos filhos são partes dele (ex.: classe com atributos e métodos)."""
    return cell.style.get("childLayout") in _COMPARTMENT_LAYOUTS or cell.style.shape in _COMPARTMENT_SHAPES


class FlowMode(Enum):
    DIRECTED = "directed"  # segue as setas para frente e para trás (transitivo)
    DOWNSTREAM = "downstream"  # só o que sai do elemento (transitivo)
    UPSTREAM = "upstream"  # só o que chega ao elemento (transitivo)
    NEIGHBORS = "neighbors"  # apenas ligações diretas
    COMPONENT = "component"  # tudo o que está ligado, ignorando a direção

    @property
    def label(self) -> str:
        return {
            FlowMode.DIRECTED: "Fluxo (direção das setas)",
            FlowMode.DOWNSTREAM: "Somente saídas",
            FlowMode.UPSTREAM: "Somente entradas",
            FlowMode.NEIGHBORS: "Vizinhos diretos",
            FlowMode.COMPONENT: "Tudo que está conectado",
        }[self]


@dataclass(frozen=True, slots=True)
class FlowLink:
    """Uma ligação do fluxo, já normalizada para as unidades selecionáveis."""

    edge_id: str
    source_unit: str | None
    target_unit: str | None
    depth: int


@dataclass(frozen=True, slots=True)
class FlowResult:
    focus_id: str
    focus_unit: str
    unit_ids: frozenset[str]  # unidades alcançadas (inclui o foco)
    vertex_ids: frozenset[str]  # vértices a destacar (unidades + partes + contexto)
    edge_ids: frozenset[str]  # arestas a destacar
    label_ids: frozenset[str]  # rótulos de arestas a destacar
    links: tuple[FlowLink, ...] = field(default=())

    def is_highlighted(self, cell_id: str) -> bool:
        return cell_id in self.vertex_ids or cell_id in self.edge_ids or cell_id in self.label_ids

    def incoming(self) -> tuple[FlowLink, ...]:
        return tuple(link for link in self.links if link.target_unit == self.focus_unit)

    def outgoing(self) -> tuple[FlowLink, ...]:
        return tuple(link for link in self.links if link.source_unit == self.focus_unit)


class FlowAnalyzer:
    """Constrói o grafo de unidades de uma página e calcula o fluxo de um elemento."""

    def __init__(self, page: DiagramPage) -> None:
        self._page = page
        self._unit_cache: dict[str, str] = {}
        self._out: dict[str, list[tuple[str, str | None]]] = {}
        self._in: dict[str, list[tuple[str, str | None]]] = {}
        self._edge_ends: dict[str, tuple[str | None, str | None]] = {}
        self._build()

    # ------------------------------------------------------------------ grafo
    def unit_of(self, cell_id: str) -> str:
        """Unidade selecionável que contém a célula (ex.: a classe de um atributo)."""
        cached = self._unit_cache.get(cell_id)
        if cached is not None:
            return cached
        page = self._page
        cell = page.find(cell_id)
        current = cell
        while current is not None and current.parent_id is not None:
            parent = page.find(current.parent_id)
            if parent is None or not parent.vertex or not is_compartment_owner(parent):
                break
            current = parent
        unit = current.id if current is not None else cell_id
        self._unit_cache[cell_id] = unit
        return unit

    def _build(self) -> None:
        for edge in self._page.edges():
            src = self.unit_of(edge.source_id) if edge.source_id and edge.source_id in self._page else None
            tgt = self.unit_of(edge.target_id) if edge.target_id and edge.target_id in self._page else None
            self._edge_ends[edge.id] = (src, tgt)
            if src is not None:
                self._out.setdefault(src, []).append((edge.id, tgt))
            if tgt is not None:
                self._in.setdefault(tgt, []).append((edge.id, src))

    # ------------------------------------------------------------------ análise
    def analyze(self, cell_id: str, mode: FlowMode = FlowMode.DIRECTED) -> FlowResult:
        page = self._page
        cell = page.get(cell_id)

        # Rótulo de aresta → analisa a aresta.
        if not cell.edge and cell.parent_id is not None:
            parent = page.find(cell.parent_id)
            if parent is not None and parent.edge:
                cell = parent

        if cell.edge:
            return self._analyze_edge(cell, cell_id)

        focus_unit = self.unit_of(cell.id)
        units: set[str] = {focus_unit}
        edges: set[str] = set()
        links: list[FlowLink] = []

        if mode in (FlowMode.DIRECTED, FlowMode.DOWNSTREAM):
            self._walk(focus_unit, self._out, forward=True, units=units, edges=edges, links=links)
        if mode in (FlowMode.DIRECTED, FlowMode.UPSTREAM):
            self._walk(focus_unit, self._in, forward=False, units=units, edges=edges, links=links)
        if mode is FlowMode.NEIGHBORS:
            self._walk(focus_unit, self._out, forward=True, units=units, edges=edges, links=links, max_depth=1)
            self._walk(focus_unit, self._in, forward=False, units=units, edges=edges, links=links, max_depth=1)
        if mode is FlowMode.COMPONENT:
            self._walk_undirected(focus_unit, units, edges, links)

        return self._result(cell_id, focus_unit, units, edges, links)

    def _walk(
        self,
        start: str,
        adjacency: dict[str, list[tuple[str, str | None]]],
        *,
        forward: bool,
        units: set[str],
        edges: set[str],
        links: list[FlowLink],
        max_depth: int | None = None,
    ) -> None:
        visited = {start}
        queue: deque[tuple[str, int]] = deque([(start, 0)])
        while queue:
            unit, depth = queue.popleft()
            if max_depth is not None and depth >= max_depth:
                continue
            for edge_id, other in adjacency.get(unit, ()):
                if edge_id not in edges:
                    edges.add(edge_id)
                    src, tgt = (unit, other) if forward else (other, unit)
                    links.append(FlowLink(edge_id, src, tgt, depth + 1))
                if other is not None:
                    units.add(other)
                    if other not in visited:
                        visited.add(other)
                        queue.append((other, depth + 1))

    def _walk_undirected(
        self, start: str, units: set[str], edges: set[str], links: list[FlowLink]
    ) -> None:
        visited = {start}
        queue: deque[tuple[str, int]] = deque([(start, 0)])
        while queue:
            unit, depth = queue.popleft()
            neighbours = [(e, o, True) for e, o in self._out.get(unit, ())] + [
                (e, o, False) for e, o in self._in.get(unit, ())
            ]
            for edge_id, other, forward in neighbours:
                if edge_id not in edges:
                    edges.add(edge_id)
                    src, tgt = (unit, other) if forward else (other, unit)
                    links.append(FlowLink(edge_id, src, tgt, depth + 1))
                if other is not None and other not in visited:
                    visited.add(other)
                    units.add(other)
                    queue.append((other, depth + 1))

    def _analyze_edge(self, edge: Cell, focus_id: str) -> FlowResult:
        src, tgt = self._edge_ends.get(edge.id, (None, None))
        units = {u for u in (src, tgt) if u is not None}
        links = [FlowLink(edge.id, src, tgt, 1)]
        return self._result(focus_id, edge.id, units, {edge.id}, links)

    def _result(
        self,
        focus_id: str,
        focus_unit: str,
        units: set[str],
        edges: set[str],
        links: list[FlowLink],
    ) -> FlowResult:
        page = self._page
        vertices: set[str] = set()
        for unit in units:
            if unit not in page:
                continue
            vertices.add(unit)
            for part in page.descendants(unit):
                if part.vertex:
                    vertices.add(part.id)
            # Contêineres (pacotes, partições) ficam visíveis como contexto.
            for ancestor in page.ancestors(unit):
                if ancestor.vertex:
                    vertices.add(ancestor.id)
        labels: set[str] = set()
        for edge_id in edges:
            for child in page.children_of(edge_id):
                labels.add(child.id)
        return FlowResult(
            focus_id=focus_id,
            focus_unit=focus_unit,
            unit_ids=frozenset(units),
            vertex_ids=frozenset(vertices),
            edge_ids=frozenset(edges),
            label_ids=frozenset(labels),
            links=tuple(links),
        )
