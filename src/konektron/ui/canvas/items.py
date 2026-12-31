"""Itens gráficos da área de desenho: vértices, ligações e rótulos de ligações."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPainterPathStroker, QPen
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsObject,
    QGraphicsSceneHoverEvent,
    QGraphicsSceneMouseEvent,
    QStyleOptionGraphicsItem,
    QWidget,
)

from konektron.domain.model import Cell
from konektron.domain.stencil import oriented, pins_of
from konektron.domain.style import Style
from konektron.ui.canvas.labels import Label
from konektron.ui.canvas.routing import draw_marker, label_anchor, polyline_path
from konektron.ui.canvas.shapes import (
    apply_dash,
    desaturate,
    painter_for,
    parse_color,
    parse_dash_pattern,
    resolve_paint,
)

if TYPE_CHECKING:
    from konektron.ui.canvas.scene import DiagramScene

DIM_OPACITY = 0.22
HANDLE_SIZE = 8.0
MIN_SIZE = 10.0


class FlowState(Enum):
    NORMAL = "normal"
    FOCUS = "focus"  # elemento selecionado
    LIT = "lit"  # conectado ao selecionado
    DIM = "dim"  # não conectado (visualmente desabilitado)


class CellItem(QGraphicsObject):
    """Base comum: guarda a célula e o estado de destaque do fluxo."""

    def __init__(self, ctx: DiagramScene, cell: Cell) -> None:
        super().__init__()
        self.ctx = ctx
        self.cell = cell
        self.cell_id = cell.id
        self.flow_state = FlowState.NORMAL

    def set_flow_state(self, state: FlowState) -> None:
        if state is self.flow_state:
            return
        self.flow_state = state
        self.setOpacity(DIM_OPACITY if state is FlowState.DIM else 1.0)
        self.update()

    @property
    def dimmed(self) -> bool:
        return self.flow_state is FlowState.DIM

    @property
    def highlighted(self) -> bool:
        return self.flow_state in (FlowState.FOCUS, FlowState.LIT)

    def mouseDoubleClickEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        self.ctx.editLabelRequested.emit(self.cell_id)
        event.accept()


# =============================================================================== vértice
class VertexItem(CellItem):
    def __init__(self, ctx: DiagramScene, cell: Cell, scene_rect: QRectF, *, movable: bool, member: bool) -> None:
        super().__init__(ctx, cell)
        self.style: Style = cell.style
        self.shape_painter = painter_for(cell.style)
        self.member = member  # atributo/método de uma classe
        self._rect = QRectF(0, 0, max(scene_rect.width(), 1.0), max(scene_rect.height(), 1.0))
        self.label = Label(cell.label, cell.style, cell.is_html) if cell.label else None
        self._bounds = QRectF()
        self._resize_handle: str | None = None
        self._resize_origin = QRectF()
        self._syncing = False
        self.setPos(scene_rect.topLeft())
        self._last_pos = self.pos()
        flags = QGraphicsItem.GraphicsItemFlag.ItemIsSelectable | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        if movable:
            flags |= QGraphicsItem.GraphicsItemFlag.ItemIsMovable
        self.setFlags(flags)
        self.setAcceptHoverEvents(True)
        self._update_bounds()
        tooltip = cell.extra_attrs.get("tooltip") or (cell.wrapper.attrs.get("tooltip") if cell.wrapper else None)
        if tooltip:
            self.setToolTip(tooltip)

    # ------------------------------------------------------------------ geometria
    @property
    def movable(self) -> bool:
        return bool(self.flags() & QGraphicsItem.GraphicsItemFlag.ItemIsMovable)

    def scene_rect(self) -> QRectF:
        return self._rect.translated(self.pos())

    def local_rect(self) -> QRectF:
        return QRectF(self._rect)

    def outline(self) -> QPainterPath:
        """Contorno em coordenadas da cena (usado para encostar as ligações)."""
        path = self.shape_painter.path(self._rect, self.style)
        return path.translated(self.pos())

    def _update_bounds(self) -> None:
        self.prepareGeometryChange()
        bounds = QRectF(self._rect)
        if self.label is not None:
            label_bounds = self.label.bounds(self._rect, self.shape_painter.label_rect(self._rect, self.style))
            if not label_bounds.isNull():
                bounds = bounds.united(label_bounds)
        self._bounds = bounds.adjusted(-HANDLE_SIZE, -HANDLE_SIZE, HANDLE_SIZE, HANDLE_SIZE)

    def boundingRect(self) -> QRectF:
        return self._bounds

    def shape(self) -> QPainterPath:
        path = self.shape_painter.hit_path(self._rect, self.style)
        if self.label is not None and self.style.get("verticalLabelPosition") in ("bottom", "top"):
            label_bounds = self.label.bounds(self._rect, self.shape_painter.label_rect(self._rect, self.style))
            if not label_bounds.isNull():
                path.addRect(label_bounds)
        if self.isSelected():
            path.addRect(self._rect.adjusted(-HANDLE_SIZE, -HANDLE_SIZE, HANDLE_SIZE, HANDLE_SIZE))
        return path

    # ------------------------------------------------------------------ desenho
    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget | None = None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint = resolve_paint(self.style, self.shape_painter, self.dimmed)
        self.shape_painter.paint(painter, self._rect, self.style, paint)
        if self.label is not None:
            self.label.paint(painter, self._rect, self.shape_painter.label_rect(self._rect, self.style),
                             paint.font_color)
        if self.highlighted and not self.member:
            self._paint_highlight(painter)
        if self.isSelected():
            self._paint_selection(painter)
        if self.ctx.connect_active:
            self._paint_pins(painter)

    def _paint_pins(self, painter: QPainter) -> None:
        painter.setPen(QPen(QColor(self.ctx.tokens["selection"]), 1.5))
        painter.setBrush(QBrush(QColor("#FFFFFF")))
        for pin in pins_of(self.style):
            x, y = oriented(*pin, self.style)
            painter.drawEllipse(QPointF(self._rect.width() * x, self._rect.height() * y), 3, 3)

    def _paint_highlight(self, painter: QPainter) -> None:
        tokens = self.ctx.tokens
        focus = self.flow_state is FlowState.FOCUS
        color = QColor(tokens["flow_focus"] if focus else tokens["flow_lit"])
        outline = self.shape_painter.path(self._rect, self.style)
        if self.shape_painter.hit_path(self._rect, self.style).isEmpty() or self.style.shape in ("text", "line"):
            outline = QPainterPath()
            outline.addRoundedRect(self._rect.adjusted(-3, -3, 3, 3), 4, 4)
        glow = QColor(color)
        glow.setAlpha(70)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(glow, 8 if focus else 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                            Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(outline)
        painter.setPen(QPen(color, 2.5 if focus else 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                            Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(outline)

    def _paint_selection(self, painter: QPainter) -> None:
        color = QColor(self.ctx.tokens["selection"])
        pen = QPen(color, 1, Qt.PenStyle.DashLine)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(self._rect.adjusted(-2, -2, 2, 2))
        if self._can_resize():
            painter.setPen(QPen(color, 1))
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            for handle in self._handles().values():
                painter.drawRect(handle)

    # ------------------------------------------------------------------ redimensionar
    def _can_resize(self) -> bool:
        return (
            self.isSelected()
            and self.ctx.single_selection() is self
            and self.style.get("resizable") != "0"
            and not self.ctx.read_only
        )

    def _handles(self) -> dict[str, QRectF]:
        r, s = self._rect, HANDLE_SIZE
        corners = {
            "tl": r.topLeft(),
            "tr": r.topRight(),
            "bl": r.bottomLeft(),
            "br": r.bottomRight(),
        }
        return {k: QRectF(p.x() - s / 2, p.y() - s / 2, s, s) for k, p in corners.items()}

    def _handle_at(self, pos: QPointF) -> str | None:
        if not self._can_resize():
            return None
        for key, rect in self._handles().items():
            if rect.adjusted(-2, -2, 2, 2).contains(pos):
                return key
        return None

    def hoverMoveEvent(self, event: QGraphicsSceneHoverEvent) -> None:
        handle = self._handle_at(event.pos())
        if handle in ("tl", "br"):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif handle in ("tr", "bl"):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        elif self.movable:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.unsetCursor()
        super().hoverMoveEvent(event)

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self.member and event.button() == Qt.MouseButton.LeftButton and not self.isSelected():
            # Como no draw.io: o 1º clique num atributo seleciona (e arrasta) a classe inteira.
            owner = self.ctx.parent_item(self)
            if owner is not None and not owner.isSelected():
                event.ignore()
                return
        handle = self._handle_at(event.pos()) if event.button() == Qt.MouseButton.LeftButton else None
        if handle is not None:
            self._resize_handle = handle
            self._resize_origin = self.scene_rect()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._resize_handle is None:
            super().mouseMoveEvent(event)
            return
        o = self._resize_origin
        p = event.scenePos()
        left, top, right, bottom = o.left(), o.top(), o.right(), o.bottom()
        if "l" in self._resize_handle:
            left = min(p.x(), right - MIN_SIZE)
        else:
            right = max(p.x(), left + MIN_SIZE)
        if "t" in self._resize_handle:
            top = min(p.y(), bottom - MIN_SIZE)
        else:
            bottom = max(p.y(), top + MIN_SIZE)
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier and o.height() > 0:
            ratio = o.width() / o.height()
            width = right - left
            height = width / ratio
            if "t" in self._resize_handle:
                top = bottom - height
            else:
                bottom = top + height
        self._syncing = True
        self.setPos(left, top)
        self._last_pos = self.pos()
        self._syncing = False
        self._rect = QRectF(0, 0, right - left, bottom - top)
        self._update_bounds()
        self.update()
        self.ctx.on_vertex_geometry_changed(self)
        event.accept()

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._resize_handle is not None:
            self._resize_handle = None
            if self.scene_rect() != self._resize_origin:
                self.ctx.itemResized.emit(self.cell_id, self.scene_rect())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    # ------------------------------------------------------------------ mover
    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: Any) -> Any:
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged and not self._syncing:
            new_pos = self.pos()
            delta = new_pos - self._last_pos
            self._last_pos = new_pos
            if delta.x() or delta.y():
                self.ctx.on_vertex_dragged(self, delta)
        elif change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self._update_bounds()
        return super().itemChange(change, value)

    def follow(self, delta: QPointF) -> None:
        """Move junto com o pai (ex.: atributo acompanha a classe)."""
        self._syncing = True
        self.moveBy(delta.x(), delta.y())
        self._last_pos = self.pos()
        self._syncing = False


# =============================================================================== aresta
class EdgeItem(CellItem):
    def __init__(self, ctx: DiagramScene, cell: Cell) -> None:
        super().__init__(ctx, cell)
        self.style: Style = cell.style
        self.label = Label(cell.label, cell.style, cell.is_html) if cell.label else None
        self.points: list[QPointF] = []
        self._path = QPainterPath()
        self._label_rect = QRectF()
        self._bounds = QRectF()
        self.label_items: list[EdgeLabelItem] = []
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setAcceptHoverEvents(True)
        self.update_route()

    def update_route(self) -> None:
        self.prepareGeometryChange()
        self.points = self.ctx.route_for(self.cell)
        self._path = polyline_path(self.points, rounded=self.style.flag("rounded") and len(self.points) > 2)
        geo = self.cell.geometry
        if self.label is not None and self.points:
            anchor = label_anchor(self.points, geo.x if geo else 0.0, geo.y if geo else 0.0,
                                  geo.offset if geo else None)
            self._label_rect = self.label.rect_at(anchor)
        bounds = self._path.boundingRect().adjusted(-24, -24, 24, 24)
        if not self._label_rect.isNull():
            bounds = bounds.united(self._label_rect.adjusted(-4, -4, 4, 4))
        self._bounds = bounds
        for item in self.label_items:
            item.reposition(self.points)
        self.update()

    def boundingRect(self) -> QRectF:
        return self._bounds

    def shape(self) -> QPainterPath:
        stroker = QPainterPathStroker()
        stroker.setWidth(12)
        path = stroker.createStroke(self._path)
        if not self._label_rect.isNull():
            path.addRect(self._label_rect)
        return path

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget | None = None) -> None:
        if len(self.points) < 2:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        tokens = self.ctx.tokens
        style = self.style
        base = parse_color(style.get("strokeColor"), "#000000") or QColor("#000000")
        width = max(style.float("strokeWidth", 1.0), 0.5)
        color = (desaturate(base) or base) if self.dimmed else base
        if self.highlighted:
            color = QColor(tokens["flow_focus"] if self.flow_state is FlowState.FOCUS else tokens["flow_lit"])
            glow = QColor(color)
            glow.setAlpha(60)
            painter.setPen(QPen(glow, width + 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                                Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(self._path)
            width = max(width + 1.2, 2.2)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if style.get("shape") == "link":
            # Linha dupla (ex.: participação total no MER): sem pontas de seta.
            gap = max(style.float("width", 4.0), 1.0)
            painter.setPen(QPen(color, gap + 2 * width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap,
                                Qt.PenJoinStyle.MiterJoin))
            painter.drawPath(self._path)
            painter.setPen(QPen(QColor("#FFFFFF"), gap, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap,
                                Qt.PenJoinStyle.MiterJoin))
            painter.drawPath(self._path)
            if self.highlighted and self.ctx.animate_flow:
                self._paint_flow_animation(painter, width)
            self._paint_labels_and_selection(painter)
            return
        pen = QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.RoundJoin)
        if style.flag("dashed"):
            apply_dash(pen, parse_dash_pattern(style))
        painter.setPen(pen)
        painter.drawPath(self._path)

        if self.highlighted and self.ctx.animate_flow:
            self._paint_flow_animation(painter, width)

        end_kind = style.get("endArrow", "classic")
        start_kind = style.get("startArrow", "none")
        draw_marker(painter, end_kind, self.points[-1], self.points[-2], style.float("endSize", 6.0),
                    style.flag("endFill", True), color, width)
        draw_marker(painter, start_kind, self.points[0], self.points[1], style.float("startSize", 6.0),
                    style.flag("startFill", True), color, width)
        self._paint_labels_and_selection(painter)

    def _paint_labels_and_selection(self, painter: QPainter) -> None:
        style = self.style
        tokens = self.ctx.tokens
        if self.label is not None and not self._label_rect.isNull():
            font_color = parse_color(style.get("fontColor"), "#000000") or QColor("#000000")
            if self.dimmed:
                font_color = desaturate(font_color, 0.55) or font_color
            background = parse_color(style.get("labelBackgroundColor"), "#FFFFFF")
            self.label.paint_in(painter, self._label_rect, font_color, background)

        if self.isSelected():
            sel = QPen(QColor(tokens["selection"]), 1, Qt.PenStyle.DashLine)
            sel.setCosmetic(True)
            painter.setPen(sel)
            painter.setBrush(QBrush(QColor("#FFFFFF")))
            for point in self.points:
                painter.drawEllipse(point, 3.5, 3.5)

    def _paint_flow_animation(self, painter: QPainter, width: float) -> None:
        """"Formigas andando" no sentido da seta: mostra a direção do fluxo."""
        pen = QPen(QColor("#FFFFFF"), max(width - 0.6, 1.2))
        pen.setStyle(Qt.PenStyle.CustomDashLine)
        pen.setDashPattern([2.0, 6.0])
        pen.setDashOffset(-self.ctx.flow_phase / max(width - 0.6, 1.2))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawPath(self._path)

    def set_flow_state(self, state: FlowState) -> None:
        super().set_flow_state(state)
        for item in self.label_items:
            item.set_flow_state(state)


class EdgeLabelItem(CellItem):
    """Rótulo filho de uma aresta (ex.: multiplicidade ``1..*``)."""

    def __init__(self, ctx: DiagramScene, cell: Cell, edge: EdgeItem) -> None:
        super().__init__(ctx, cell)
        self.edge = edge
        self.label = Label(cell.label, cell.style, cell.is_html)
        self._rect = QRectF()
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        edge.label_items.append(self)
        self.reposition(edge.points)

    def reposition(self, points: list[QPointF]) -> None:
        self.prepareGeometryChange()
        geo = self.cell.geometry
        if not points or geo is None:
            self._rect = QRectF()
            return
        anchor = label_anchor(points, geo.x, geo.y, geo.offset)
        self._rect = self.label.rect_at(anchor)
        self.update()

    def boundingRect(self) -> QRectF:
        return self._rect.adjusted(-4, -4, 4, 4)

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget: QWidget | None = None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        style = self.cell.style
        color = parse_color(style.get("fontColor"), "#000000") or QColor("#000000")
        if self.dimmed:
            color = desaturate(color, 0.55) or color
        elif self.highlighted:
            color = QColor(self.ctx.tokens["flow_lit"])
        background = parse_color(style.get("labelBackgroundColor"), "#FFFFFF")
        self.label.paint_in(painter, self._rect, color, background)
        if self.isSelected():
            pen = QPen(QColor(self.ctx.tokens["selection"]), 1, Qt.PenStyle.DashLine)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(self._rect.adjusted(-2, -2, 2, 2))
