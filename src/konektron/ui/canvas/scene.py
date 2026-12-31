"""Cena do diagrama: monta os itens a partir da página e cuida da interação na área de desenho."""

from __future__ import annotations

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsLineItem,
    QGraphicsScene,
    QGraphicsSceneDragDropEvent,
    QGraphicsSceneMouseEvent,
)

from konektron.domain.flow import FlowResult, is_compartment_owner
from konektron.domain.model import Cell, DiagramPage
from konektron.domain.stencil import Pin, oriented, pins_of
from konektron.ui.canvas.items import CellItem, EdgeItem, EdgeLabelItem, FlowState, VertexItem
from konektron.ui.canvas.routing import Terminal, compute_route

PALETTE_MIME = "application/x-konektron-palette"
SCENE_MARGIN = 600.0


class DiagramScene(QGraphicsScene):
    selectionIdsChanged = Signal(list)
    itemsMoved = Signal(object)  # {cell_id: (dx, dy)}
    itemResized = Signal(str, QRectF)
    editLabelRequested = Signal(str)
    connectRequested = Signal(str, str, object)  # origem, destino, pinos {"exitX": ...}
    connectModeChanged = Signal(bool)
    paletteDropped = Signal(str, QPointF)

    def __init__(self, tokens: dict[str, str], parent: object | None = None) -> None:
        super().__init__(parent)
        self.tokens = tokens
        self.read_only = False
        self.draw_background = True
        self.animate_flow = True
        self.flow_phase = 0.0
        self.page: DiagramPage | None = None
        self.vertex_items: dict[str, VertexItem] = {}
        self.edge_items: dict[str, EdgeItem] = {}
        self.label_items: dict[str, EdgeLabelItem] = {}
        self._edges_by_vertex: dict[str, list[EdgeItem]] = {}
        self._flow: FlowResult | None = None
        self._rebuilding = False
        self._press_positions: dict[str, QPointF] = {}
        self._connect_active = False
        self._connect_source: str | None = None
        self._connect_pin: Pin | None = None
        self._connect_line: QGraphicsLineItem | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._tick)
        self.selectionChanged.connect(self._on_selection_changed)

    # ================================================================== montagem
    def set_tokens(self, tokens: dict[str, str]) -> None:
        self.tokens = tokens
        self.update()

    def set_page(self, page: DiagramPage | None, keep_selection: list[str] | None = None) -> None:
        self.page = page
        self.rebuild(keep_selection or [])

    def rebuild(self, keep_selection: list[str] | None = None) -> None:
        self._rebuilding = True
        self.cancel_connect()
        self.clear()
        self.vertex_items.clear()
        self.edge_items.clear()
        self.label_items.clear()
        self._edges_by_vertex.clear()
        page = self.page
        if page is None:
            self._rebuilding = False
            return

        hidden = self._hidden_ids(page)
        edge_cells: list[tuple[int, Cell]] = []
        label_cells: list[tuple[int, Cell]] = []
        for z, cell in enumerate(page):
            if cell.id in hidden:
                continue
            parent = page.find(cell.parent_id)
            if cell.vertex and parent is not None and parent.edge:
                label_cells.append((z, cell))
            elif cell.vertex and cell.geometry is not None:
                member = parent is not None and parent.vertex and is_compartment_owner(parent)
                locked = cell.style.flag("locked") or cell.style.get("movable") == "0"
                rect = page.absolute_rect(cell)
                item = VertexItem(
                    self,
                    cell,
                    QRectF(rect.x, rect.y, rect.width, rect.height),
                    movable=not member and not locked and not self.read_only,
                    member=member,
                )
                item.setZValue(z)
                self.addItem(item)
                self.vertex_items[cell.id] = item
            elif cell.edge:
                edge_cells.append((z, cell))

        for z, cell in edge_cells:
            edge = EdgeItem(self, cell)
            edge.setZValue(z)
            self.addItem(edge)
            self.edge_items[cell.id] = edge
            for end in (cell.source_id, cell.target_id):
                if end:
                    self._edges_by_vertex.setdefault(end, []).append(edge)
        for z, cell in label_cells:
            owner = self.edge_items.get(cell.parent_id or "")
            if owner is None:
                continue
            label = EdgeLabelItem(self, cell, owner)
            label.setZValue(z)
            self.addItem(label)
            self.label_items[cell.id] = label

        self._update_scene_rect()
        for cell_id in keep_selection or []:
            selected = self.item_for(cell_id)
            if selected is not None:
                selected.setSelected(True)
        self._rebuilding = False
        self.apply_flow(self._flow if self._flow and self._flow.focus_id in self else None)
        self._on_selection_changed()

    def __contains__(self, cell_id: object) -> bool:
        return cell_id in self.vertex_items or cell_id in self.edge_items or cell_id in self.label_items

    @staticmethod
    def _hidden_ids(page: DiagramPage) -> set[str]:
        hidden: set[str] = set()
        for cell in page:
            if cell.extra_attrs.get("visible") == "0" or (
                cell.parent_id in hidden
            ):
                hidden.add(cell.id)
                continue
            parent = page.find(cell.parent_id)
            if parent is not None and parent.extra_attrs.get("collapsed") == "1" and parent.vertex:
                hidden.add(cell.id)
        return hidden

    def _update_scene_rect(self) -> None:
        page = self.page
        bounds = self.itemsBoundingRect()
        width = float(page.model_attrs.get("pageWidth", "1169")) if page else 1169.0
        height = float(page.model_attrs.get("pageHeight", "827")) if page else 827.0
        base = QRectF(0, 0, width, height)
        self.setSceneRect(base.united(bounds).adjusted(-SCENE_MARGIN, -SCENE_MARGIN, SCENE_MARGIN, SCENE_MARGIN))

    # ================================================================== consultas
    def item_for(self, cell_id: str) -> CellItem | None:
        return self.vertex_items.get(cell_id) or self.edge_items.get(cell_id) or self.label_items.get(cell_id)

    def single_selection(self) -> QGraphicsItem | None:
        selected = self.selectedItems()
        return selected[0] if len(selected) == 1 else None

    def selected_ids(self) -> list[str]:
        items = [i for i in self.selectedItems() if isinstance(i, CellItem)]
        items.sort(key=lambda i: i.zValue())
        return [i.cell_id for i in items]

    def terminal(self, cell_id: str | None) -> Terminal | None:
        if not cell_id:
            return None
        item = self.vertex_items.get(cell_id)
        if item is None:
            return None
        style = item.style
        perimeter = ""
        if style.get("perimeter") == "lifelinePerimeter" or style.shape == "umlLifeline":
            perimeter = "lifeline"
        elif style.get("perimeter") == "orthogonalPerimeter":
            perimeter = "orthogonal"
        return Terminal(item.scene_rect(), item.outline(), perimeter, style if pins_of(style) else None)

    def route_for(self, cell: Cell) -> list[QPointF]:
        page = self.page
        geo = cell.geometry
        origin = page.absolute_origin(cell) if page else None
        ox, oy = (origin.x, origin.y) if origin else (0.0, 0.0)
        waypoints = [QPointF(p.x + ox, p.y + oy) for p in (geo.points if geo else [])]
        sp = QPointF(geo.source_point.x + ox, geo.source_point.y + oy) if geo and geo.source_point else None
        tp = QPointF(geo.target_point.x + ox, geo.target_point.y + oy) if geo and geo.target_point else None
        source = self.terminal(cell.source_id)
        target = self.terminal(cell.target_id)
        if source is None and sp is None and target is None and tp is None:
            return []
        return compute_route(cell.style, source, target, waypoints, sp, tp)

    def edges_touching(self, vertex_ids: list[str]) -> list[EdgeItem]:
        seen: dict[str, EdgeItem] = {}
        for vertex_id in vertex_ids:
            for edge in self._edges_by_vertex.get(vertex_id, ()):
                seen[edge.cell_id] = edge
        return list(seen.values())

    def parent_item(self, item: VertexItem) -> VertexItem | None:
        if self.page is None:
            return None
        cell = self.page.find(item.cell_id)
        return self.vertex_items.get(cell.parent_id or "") if cell is not None else None

    def descendant_items(self, cell_id: str) -> list[VertexItem]:
        if self.page is None:
            return []
        return [self.vertex_items[c.id] for c in self.page.descendants(cell_id) if c.id in self.vertex_items]

    # ================================================================== callbacks dos itens
    def on_vertex_dragged(self, item: VertexItem, delta: QPointF) -> None:
        moved = [item.cell_id]
        for child in self.descendant_items(item.cell_id):
            if not (child.isSelected() and child.movable):
                child.follow(delta)
            moved.append(child.cell_id)
        for edge in self.edges_touching(moved):
            edge.update_route()

    def on_vertex_geometry_changed(self, item: VertexItem) -> None:
        for edge in self.edges_touching([item.cell_id]):
            edge.update_route()

    # ================================================================== fluxo
    def apply_flow(self, result: FlowResult | None) -> None:
        self._flow = result
        items: list[CellItem] = [*self.vertex_items.values(), *self.edge_items.values(), *self.label_items.values()]
        if result is None:
            for item in items:
                item.set_flow_state(FlowState.NORMAL)
            self._timer.stop()
            return
        page = self.page
        focus_cells = {result.focus_id}
        if page is not None and result.focus_unit in page:
            focus_cells.add(result.focus_unit)
        for vertex_id, item in self.vertex_items.items():
            if vertex_id in focus_cells:
                item.set_flow_state(FlowState.FOCUS)
            elif vertex_id in result.vertex_ids:
                item.set_flow_state(FlowState.LIT)
            else:
                item.set_flow_state(FlowState.DIM)
        for edge_id, edge in self.edge_items.items():
            if edge_id in focus_cells:
                edge.set_flow_state(FlowState.FOCUS)
            elif edge_id in result.edge_ids:
                edge.set_flow_state(FlowState.LIT)
            else:
                edge.set_flow_state(FlowState.DIM)
        for label_id, label in self.label_items.items():
            label.set_flow_state(FlowState.LIT if label_id in result.label_ids else FlowState.DIM)
        if self.animate_flow and result.edge_ids:
            self._timer.start()
        else:
            self._timer.stop()

    def set_animate_flow(self, enabled: bool) -> None:
        self.animate_flow = enabled
        self.apply_flow(self._flow)

    def _tick(self) -> None:
        self.flow_phase = (self.flow_phase + 1.0) % 10_000
        for edge in self.edge_items.values():
            if edge.highlighted:
                edge.update()

    # ================================================================== seleção
    def _on_selection_changed(self) -> None:
        if self._rebuilding:
            return
        self.selectionIdsChanged.emit(self.selected_ids())

    def select_ids(self, ids: list[str]) -> None:
        self._rebuilding = True
        self.clearSelection()
        for cell_id in ids:
            item = self.item_for(cell_id)
            if item is not None:
                item.setSelected(True)
        self._rebuilding = False
        self._on_selection_changed()

    # ================================================================== modo de conexão
    @property
    def connect_active(self) -> bool:
        return self._connect_active

    def start_connect(self) -> None:
        self.cancel_connect()
        self._connect_active = True
        self.clearSelection()
        self.connectModeChanged.emit(True)
        self.update()  # mostra os pinos

    def cancel_connect(self) -> None:
        was_active = self._connect_active
        self._connect_active = False
        self._connect_source = None
        self._connect_pin = None
        if self._connect_line is not None:
            if self._connect_line.scene() is self:
                self.removeItem(self._connect_line)
            self._connect_line = None
        if was_active:
            self.connectModeChanged.emit(False)
            self.update()

    @staticmethod
    def nearest_pin(item: VertexItem, pos: QPointF) -> tuple[Pin | None, QPointF]:
        """Pino mais próximo do clique (e onde ele está na cena); sem pinos, o centro."""
        rect = item.scene_rect()
        best: tuple[Pin | None, QPointF] = (None, rect.center())
        distance = float("inf")
        for pin in pins_of(item.style):
            x, y = oriented(*pin, item.style)
            point = QPointF(rect.left() + rect.width() * x, rect.top() + rect.height() * y)
            gap = QLineF(point, pos).length()
            if gap < distance:
                best, distance = (pin, point), gap
        return best

    def vertex_at(self, pos: QPointF) -> VertexItem | None:
        for item in self.items(pos, Qt.ItemSelectionMode.IntersectsItemShape, Qt.SortOrder.DescendingOrder):
            if isinstance(item, VertexItem):
                if item.member and self.page is not None:
                    parent_id = self.page.get(item.cell_id).parent_id
                    return self.vertex_items.get(parent_id or "", item)
                return item
        return None

    # ================================================================== mouse / teclado
    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._connect_active and event.button() == Qt.MouseButton.LeftButton:
            target = self.vertex_at(event.scenePos())
            if self._connect_source is None:
                if target is not None:
                    self._connect_source = target.cell_id
                    self._connect_pin, center = self.nearest_pin(target, event.scenePos())
                    line = QGraphicsLineItem(center.x(), center.y(), event.scenePos().x(), event.scenePos().y())
                    pen = QPen(QColor(self.tokens["accent"]), 2, Qt.PenStyle.DashLine)
                    pen.setCosmetic(True)
                    line.setPen(pen)
                    line.setZValue(1e9)
                    self.addItem(line)
                    self._connect_line = line
            elif target is not None:
                source = self._connect_source
                ports: dict[str, str] = {}
                for prefix, pin in (("exit", self._connect_pin),
                                    ("entry", self.nearest_pin(target, event.scenePos())[0])):
                    if pin is not None:
                        ports |= {f"{prefix}X": f"{pin[0]:.4g}", f"{prefix}Y": f"{pin[1]:.4g}", f"{prefix}Dx": "0",
                                  f"{prefix}Dy": "0", f"{prefix}Perimeter": "0"}
                self.cancel_connect()
                self.connectRequested.emit(source, target.cell_id, ports)
            event.accept()
            return
        if self._connect_active and event.button() == Qt.MouseButton.RightButton:
            self.cancel_connect()
            event.accept()
            return
        super().mousePressEvent(event)
        self._press_positions = {
            item.cell_id: item.pos()
            for item in self.selectedItems()
            if isinstance(item, VertexItem) and item.movable
        }

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._connect_line is not None:
            line = self._connect_line.line()
            line.setP2(event.scenePos())
            self._connect_line.setLine(line)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        super().mouseReleaseEvent(event)
        if not self._press_positions or self.page is None:
            return
        moved: dict[str, tuple[float, float]] = {}
        for cell_id, old in self._press_positions.items():
            item = self.vertex_items.get(cell_id)
            if item is None:
                continue
            delta = item.pos() - old
            if abs(delta.x()) < 0.01 and abs(delta.y()) < 0.01:
                continue
            ancestors = {a.id for a in self.page.ancestors(cell_id)}
            if ancestors & self._press_positions.keys():
                continue  # o pai também foi movido: o filho acompanha
            moved[cell_id] = (round(delta.x(), 2), round(delta.y(), 2))
        self._press_positions = {}
        if moved:
            self.itemsMoved.emit(moved)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape and self._connect_active:
            self.cancel_connect()
            event.accept()
            return
        super().keyPressEvent(event)

    # ================================================================== arrastar da paleta
    def dragEnterEvent(self, event: QGraphicsSceneDragDropEvent) -> None:
        if event.mimeData().hasFormat(PALETTE_MIME):
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event: QGraphicsSceneDragDropEvent) -> None:
        if event.mimeData().hasFormat(PALETTE_MIME):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event: QGraphicsSceneDragDropEvent) -> None:
        if event.mimeData().hasFormat(PALETTE_MIME):
            key = bytes(event.mimeData().data(PALETTE_MIME).data()).decode("utf-8")
            self.paletteDropped.emit(key, event.scenePos())
            event.acceptProposedAction()
        else:
            super().dropEvent(event)

    # ================================================================== fundo
    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        if not self.draw_background:
            return
        page_bg = QColor(self.page.model_attrs.get("background", "")) if self.page else QColor()
        if not page_bg.isValid() or (self.page and self.page.model_attrs.get("background") == "none"):
            page_bg = QColor(self.tokens["page_bg"])
        painter.fillRect(rect, page_bg)
        if self.page is None or self.page.model_attrs.get("grid", "1") != "1":
            return
        size = float(self.page.model_attrs.get("gridSize", "10") or 10)
        if size < 4:
            return
        view_scale = painter.worldTransform().m11()
        step = size if size * view_scale >= 6 else size * 5
        minor = QColor(self.tokens["grid"])
        major = minor.darker(108)
        left = int(rect.left() // step) * step
        top = int(rect.top() // step) * step
        x = left
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        while x < rect.right():
            pen = QPen(major if round(x / step) % 5 == 0 else minor, 0)
            painter.setPen(pen)
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            x += step
        y = top
        while y < rect.bottom():
            pen = QPen(major if round(y / step) % 5 == 0 else minor, 0)
            painter.setPen(pen)
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            y += step
