"""Desenho das formas do draw.io (Strategy: um ``ShapePainter`` por forma).

Cada painter sabe: o contorno (para preencher, clicar e calcular onde as ligações
encostam), como desenhar a forma e onde fica a área do texto.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF

from konektron.domain.stencil import is_stencil
from konektron.domain.style import Style

DEFAULT_STROKE = "#000000"
DEFAULT_FILL = "#FFFFFF"
DEFAULT_FONT = "#000000"
_LIGHT_DARK = re.compile(r"light-dark\(\s*([^,]+)\s*,", re.IGNORECASE)


def parse_color(value: str | None, default: str | None) -> QColor | None:
    """Converte uma cor do draw.io. ``None`` significa "sem cor" (``none``)."""
    if value is None or value == "":
        value = default
    if value is None or value.lower() == "none":
        return None
    if value.lower() in ("default", "inherit", "swimlane"):
        value = default or DEFAULT_STROKE
    match = _LIGHT_DARK.match(value)
    if match:
        value = match.group(1)
    color = QColor(value.strip())
    if not color.isValid():
        color = QColor(default or DEFAULT_STROKE)
    return color


def desaturate(color: QColor | None, amount: float = 0.75) -> QColor | None:
    """Versão "desabilitada" de uma cor: cinza e clareada."""
    if color is None:
        return None
    gray = 0.299 * color.red() + 0.587 * color.green() + 0.114 * color.blue()
    light = gray + (235 - gray) * amount
    value = int(max(0, min(255, light)))
    return QColor(value, value, value, color.alpha())


@dataclass(slots=True)
class Paint:
    fill: QColor | None
    stroke: QColor | None
    stroke_width: float
    dashed: bool
    font_color: QColor
    gradient: QColor | None = None
    dash_pattern: list[float] | None = None

    def pen(self) -> QPen:
        if self.stroke is None:
            return QPen(Qt.PenStyle.NoPen)
        pen = QPen(self.stroke, self.stroke_width)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        if self.dashed:
            apply_dash(pen, self.dash_pattern)
        return pen

    def brush(self) -> QBrush:
        return QBrush(self.fill) if self.fill is not None else QBrush(Qt.BrushStyle.NoBrush)


def parse_dash_pattern(style: Style) -> list[float] | None:
    raw = style.get("dashPattern")
    if not raw:
        return None
    try:
        values = [max(float(v), 0.1) for v in raw.replace(",", " ").split()]
    except ValueError:
        return None
    if len(values) % 2:
        values *= 2
    return values or None


def apply_dash(pen: QPen, pattern: list[float] | None) -> None:
    """Tracejado do draw.io (``dashPattern`` em múltiplos da largura da linha)."""
    if pattern:
        pen.setStyle(Qt.PenStyle.CustomDashLine)
        pen.setDashPattern(pattern)
    else:
        pen.setStyle(Qt.PenStyle.DashLine)



def resolve_paint(style: Style, painter: ShapePainter, dimmed: bool = False) -> Paint:
    fill_default = DEFAULT_FILL if painter.filled_by_default else "none"
    stroke_default = DEFAULT_STROKE if painter.stroked_by_default else "none"
    fill = parse_color(style.get("fillColor"), fill_default)
    stroke = parse_color(style.get("strokeColor"), stroke_default)
    font = parse_color(style.get("fontColor"), DEFAULT_FONT) or QColor(DEFAULT_FONT)
    opacity = style.float("opacity", 100.0) / 100.0
    if fill is not None:
        fill.setAlphaF(fill.alphaF() * opacity * style.float("fillOpacity", 100.0) / 100.0)
    if stroke is not None:
        stroke.setAlphaF(stroke.alphaF() * opacity * style.float("strokeOpacity", 100.0) / 100.0)
    if dimmed:
        fill, stroke = desaturate(fill), desaturate(stroke)
        font = desaturate(font, 0.55) or font
    return Paint(
        fill=fill,
        stroke=stroke,
        stroke_width=max(style.float("strokeWidth", 1.0), 0.0),
        dashed=style.flag("dashed"),
        font_color=font,
        dash_pattern=parse_dash_pattern(style),
    )


# =============================================================================== base
class ShapePainter:
    filled_by_default = True
    stroked_by_default = True
    always_double = False

    def path(self, r: QRectF, style: Style) -> QPainterPath:
        path = QPainterPath()
        path.addRect(r)
        return path

    def hit_path(self, r: QRectF, style: Style) -> QPainterPath:
        return self.path(r, style)

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        p.setPen(paint.pen())
        p.setBrush(paint.brush())
        p.drawPath(self.path(r, style))
        if self.always_double or style.flag("double"):
            m = style.float("margin", 3.0) + paint.stroke_width
            if r.width() > 2 * m and r.height() > 2 * m:
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(self.path(r.adjusted(m, m, -m, -m), style))

    def label_rect(self, r: QRectF, style: Style) -> QRectF:
        return QRectF(r)


class RectanglePainter(ShapePainter):
    def path(self, r: QRectF, style: Style) -> QPainterPath:
        path = QPainterPath()
        if style.flag("rounded"):
            radius = _arc_radius(r, style, 15.0)
            path.addRoundedRect(r, radius, radius)
        else:
            path.addRect(r)
        return path


class EllipsePainter(ShapePainter):
    def path(self, r: QRectF, style: Style) -> QPainterPath:
        path = QPainterPath()
        path.addEllipse(r)
        return path


class RhombusPainter(ShapePainter):
    def path(self, r: QRectF, style: Style) -> QPainterPath:
        c = r.center()
        return _polygon([QPointF(c.x(), r.top()), QPointF(r.right(), c.y()), QPointF(c.x(), r.bottom()),
                         QPointF(r.left(), c.y())])


class TrianglePainter(ShapePainter):
    def path(self, r: QRectF, style: Style) -> QPainterPath:
        direction = style.get("direction", "east")
        c = r.center()
        points = {
            "north": [QPointF(c.x(), r.top()), r.bottomRight(), r.bottomLeft()],
            "south": [r.topLeft(), r.topRight(), QPointF(c.x(), r.bottom())],
            "west": [QPointF(r.left(), c.y()), r.topRight(), r.bottomRight()],
        }.get(direction or "east", [r.topLeft(), QPointF(r.right(), c.y()), r.bottomLeft()])
        return _polygon(points)


class HexagonPainter(ShapePainter):
    def path(self, r: QRectF, style: Style) -> QPainterPath:
        s = min(r.width() * 0.25, r.height() * 0.5)
        c = r.center()
        return _polygon([QPointF(r.left() + s, r.top()), QPointF(r.right() - s, r.top()), QPointF(r.right(), c.y()),
                         QPointF(r.right() - s, r.bottom()), QPointF(r.left() + s, r.bottom()), QPointF(r.left(), c.y())])


class ParallelogramPainter(ShapePainter):
    def path(self, r: QRectF, style: Style) -> QPainterPath:
        s = r.width() * 0.2
        return _polygon([QPointF(r.left() + s, r.top()), r.topRight(), QPointF(r.right() - s, r.bottom()),
                         r.bottomLeft()])


class DocumentPainter(ShapePainter):
    def path(self, r: QRectF, style: Style) -> QPainterPath:
        wave = r.height() * 0.15
        path = QPainterPath(r.topLeft())
        path.lineTo(r.topRight())
        path.lineTo(r.right(), r.bottom() - wave)
        path.cubicTo(r.right() - r.width() * 0.25, r.bottom() - wave * 2.5, r.left() + r.width() * 0.25,
                     r.bottom() + wave * 0.5, r.left(), r.bottom() - wave)
        path.closeSubpath()
        return path


class ProcessPainter(RectanglePainter):
    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        super().paint(p, r, style, paint)
        inset = r.width() * 0.1
        p.drawLine(QLineF(r.left() + inset, r.top(), r.left() + inset, r.bottom()))
        p.drawLine(QLineF(r.right() - inset, r.top(), r.right() - inset, r.bottom()))


class PartialRectanglePainter(ShapePainter):
    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(paint.brush())
        p.drawRect(r)
        p.setPen(paint.pen())
        if style.flag("top", True):
            p.drawLine(QLineF(r.topLeft(), r.topRight()))
        if style.flag("bottom", True):
            p.drawLine(QLineF(r.bottomLeft(), r.bottomRight()))
        if style.flag("left", True):
            p.drawLine(QLineF(r.topLeft(), r.bottomLeft()))
        if style.flag("right", True):
            p.drawLine(QLineF(r.topRight(), r.bottomRight()))


class TextPainter(ShapePainter):
    filled_by_default = False
    stroked_by_default = False


class InvisiblePainter(ShapePainter):
    """Grupos do draw.io: não têm desenho e deixam o clique passar para os filhos."""

    filled_by_default = False
    stroked_by_default = False

    def hit_path(self, r: QRectF, style: Style) -> QPainterPath:
        return QPainterPath()

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        return


class LinePainter(ShapePainter):
    """Separador de compartimentos de classe (``line``)."""

    filled_by_default = False

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        p.setPen(paint.pen())
        y = r.center().y()
        p.drawLine(QLineF(r.left(), y, r.right(), y))


class SwimlanePainter(ShapePainter):
    """Contêiner com cabeçalho: classes UML, partições, estados compostos."""

    @staticmethod
    def header(r: QRectF, style: Style) -> QRectF:
        size = style.float("startSize", 23.0)
        if not style.flag("horizontal", True):
            return QRectF(r.left(), r.top(), min(size, r.width()), r.height())
        return QRectF(r.left(), r.top(), r.width(), min(size, r.height()))

    def path(self, r: QRectF, style: Style) -> QPainterPath:
        return RectanglePainter().path(r, style)

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        header = self.header(r, style)
        outline = self.path(r, style)
        body_fill = parse_color(style.get("swimlaneFillColor"), "none")
        p.setPen(Qt.PenStyle.NoPen)
        if body_fill is not None:
            p.setBrush(QBrush(body_fill))
            p.drawPath(outline)
        if paint.fill is not None:
            clip = QPainterPath()
            clip.addRect(header)
            p.setBrush(paint.brush())
            p.drawPath(outline.intersected(clip))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(paint.pen())
        p.drawPath(outline)
        if style.flag("swimlaneLine", True):
            if style.flag("horizontal", True):
                p.drawLine(QLineF(header.left(), header.bottom(), header.right(), header.bottom()))
            else:
                p.drawLine(QLineF(header.right(), header.top(), header.right(), header.bottom()))

    def label_rect(self, r: QRectF, style: Style) -> QRectF:
        return self.header(r, style)


class ActorPainter(ShapePainter):
    def hit_path(self, r: QRectF, style: Style) -> QPainterPath:
        path = QPainterPath()
        path.addRect(r)
        return path

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        draw_actor(p, r, paint)


def draw_actor(p: QPainter, r: QRectF, paint: Paint) -> None:
    w, h = r.width(), r.height()
    head = QRectF(r.left() + w / 4, r.top(), w / 2, h / 4)
    p.setPen(paint.pen())
    p.setBrush(paint.brush())
    p.drawEllipse(head)
    cx = r.center().x()
    p.drawLine(QLineF(cx, head.bottom(), cx, r.top() + h * 2 / 3))
    p.drawLine(QLineF(r.left(), r.top() + h / 3, r.right(), r.top() + h / 3))
    p.drawLine(QLineF(cx, r.top() + h * 2 / 3, r.left(), r.bottom()))
    p.drawLine(QLineF(cx, r.top() + h * 2 / 3, r.right(), r.bottom()))


class FolderPainter(ShapePainter):
    """Pacote UML (``shape=folder``)."""

    @staticmethod
    def _tab(r: QRectF, style: Style) -> QRectF:
        tw = min(style.float("tabWidth", 60.0), r.width())
        th = min(style.float("tabHeight", 20.0), r.height())
        if style.get("tabPosition") == "right":
            return QRectF(r.right() - tw, r.top(), tw, th)
        return QRectF(r.left(), r.top(), tw, th)

    def path(self, r: QRectF, style: Style) -> QPainterPath:
        tab = self._tab(r, style)
        path = QPainterPath()
        path.addRect(tab)
        path.addRect(QRectF(r.left(), tab.bottom(), r.width(), r.height() - tab.height()))
        return path.simplified()

    def label_rect(self, r: QRectF, style: Style) -> QRectF:
        tab = self._tab(r, style)
        return QRectF(r.left(), tab.bottom(), r.width(), r.height() - tab.height())


class NotePainter(ShapePainter):
    def path(self, r: QRectF, style: Style) -> QPainterPath:
        s = min(style.float("size", 30.0), r.width(), r.height())
        return _polygon([r.topLeft(), QPointF(r.right() - s, r.top()), QPointF(r.right(), r.top() + s),
                         r.bottomRight(), r.bottomLeft()])

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        super().paint(p, r, style, paint)
        s = min(style.float("size", 30.0), r.width(), r.height())
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolyline(QPolygonF([QPointF(r.right() - s, r.top()), QPointF(r.right() - s, r.top() + s),
                                  QPointF(r.right(), r.top() + s)]))


class ModulePainter(RectanglePainter):
    """Ícone de componente UML 2 (``shape=module``) e componente UML 1 (``shape=component``)."""

    def __init__(self, legacy: bool = False) -> None:
        self._legacy = legacy

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        jw = style.float("jettyWidth", 20.0 if self._legacy else 8.0)
        jh = style.float("jettyHeight", 10.0 if self._legacy else 4.0)
        body = QRectF(r.left() + jw / 2, r.top(), r.width() - jw / 2, r.height())
        p.setPen(paint.pen())
        p.setBrush(paint.brush())
        p.drawRect(body)
        for factor in (0.3, 0.7) if self._legacy else (0.25, 0.6):
            y = r.top() + r.height() * factor - jh / 2
            p.drawRect(QRectF(r.left(), y, jw, jh))


class CubePainter(ShapePainter):
    """Nó de implantação (``shape=cube``)."""

    def path(self, r: QRectF, style: Style) -> QPainterPath:
        s = min(style.float("size", 20.0), r.width() / 2, r.height() / 2)
        return _polygon([QPointF(r.left(), r.top() + s), QPointF(r.left() + s, r.top()), r.topRight(),
                         QPointF(r.right(), r.bottom() - s), QPointF(r.right() - s, r.bottom()), r.bottomLeft()])

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        super().paint(p, r, style, paint)
        s = min(style.float("size", 20.0), r.width() / 2, r.height() / 2)
        front = QRectF(r.left(), r.top() + s, r.width() - s, r.height() - s)
        p.setBrush(QBrush(QColor(0, 0, 0, 18)))
        p.drawPolygon(QPolygonF([QPointF(r.left(), r.top() + s), QPointF(r.left() + s, r.top()), r.topRight(),
                                 QPointF(front.right(), front.top())]))
        p.setBrush(QBrush(QColor(0, 0, 0, 30)))
        p.drawPolygon(QPolygonF([QPointF(front.right(), front.top()), r.topRight(),
                                 QPointF(r.right(), r.bottom() - s), QPointF(front.right(), front.bottom())]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(front)

    def label_rect(self, r: QRectF, style: Style) -> QRectF:
        s = min(style.float("size", 20.0), r.width() / 2, r.height() / 2)
        return QRectF(r.left(), r.top() + s, r.width() - s, r.height() - s)


class CylinderPainter(ShapePainter):
    def path(self, r: QRectF, style: Style) -> QPainterPath:
        s = min(style.float("size", 15.0), r.height() / 2)
        path = QPainterPath()
        path.moveTo(r.left(), r.top() + s)
        path.arcTo(QRectF(r.left(), r.top(), r.width(), 2 * s), 180, -180)
        path.lineTo(r.right(), r.bottom() - s)
        path.arcTo(QRectF(r.left(), r.bottom() - 2 * s, r.width(), 2 * s), 0, -180)
        path.closeSubpath()
        return path

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        super().paint(p, r, style, paint)
        s = min(style.float("size", 15.0), r.height() / 2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        top = QPainterPath()
        top.moveTo(r.left(), r.top() + s)
        top.arcTo(QRectF(r.left(), r.top(), r.width(), 2 * s), 180, 180)
        p.drawPath(top)

    def label_rect(self, r: QRectF, style: Style) -> QRectF:
        s = min(style.float("size", 15.0), r.height() / 2)
        return QRectF(r.left(), r.top() + 2 * s, r.width(), r.height() - 3 * s)


class StartStatePainter(EllipsePainter):
    pass


class EndStatePainter(EllipsePainter):
    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        p.setPen(paint.pen() if paint.stroke else QPen(paint.fill or QColor("#000"), 1))
        p.setBrush(QBrush(QColor("#FFFFFF")))
        p.drawEllipse(r)
        inset = min(r.width(), r.height()) * 0.22
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(paint.brush())
        p.drawEllipse(r.adjusted(inset, inset, -inset, -inset))


class SumEllipsePainter(EllipsePainter):
    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        super().paint(p, r, style, paint)
        c = r.center()
        d = min(r.width(), r.height()) / 2 * math.sqrt(0.5)
        p.drawLine(QLineF(c.x() - d, c.y() - d, c.x() + d, c.y() + d))
        p.drawLine(QLineF(c.x() + d, c.y() - d, c.x() - d, c.y() + d))


class DestroyPainter(ShapePainter):
    filled_by_default = False

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        pen = paint.pen()
        pen.setWidthF(max(paint.stroke_width, 2.0))
        p.setPen(pen)
        p.drawLine(QLineF(r.topLeft(), r.bottomRight()))
        p.drawLine(QLineF(r.topRight(), r.bottomLeft()))


class BoundaryPainter(ShapePainter):
    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        draw_boundary(p, r, paint)


def draw_boundary(p: QPainter, r: QRectF, paint: Paint) -> None:
    p.setPen(paint.pen())
    p.setBrush(paint.brush())
    bar = r.width() / 6
    circle = QRectF(r.left() + bar + r.width() * 0.05, r.top(), r.width() - bar - r.width() * 0.05, r.height())
    p.drawLine(QLineF(r.left(), r.top(), r.left(), r.bottom()))
    p.drawLine(QLineF(r.left(), r.center().y(), circle.left(), r.center().y()))
    p.drawEllipse(_square_in(circle))


class EntityPainter(ShapePainter):
    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        draw_entity(p, r, paint)


def draw_entity(p: QPainter, r: QRectF, paint: Paint) -> None:
    p.setPen(paint.pen())
    p.setBrush(paint.brush())
    circle = _square_in(r)
    p.drawEllipse(circle)
    p.drawLine(QLineF(circle.left(), circle.bottom(), circle.right(), circle.bottom()))


class ControlPainter(ShapePainter):
    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        draw_control(p, r, paint)


def draw_control(p: QPainter, r: QRectF, paint: Paint) -> None:
    p.setPen(paint.pen())
    p.setBrush(paint.brush())
    circle = _square_in(r)
    p.drawEllipse(circle)
    top = QPointF(circle.center().x(), circle.top())
    s = circle.width() * 0.15
    p.drawPolyline(QPolygonF([QPointF(top.x() + s, top.y() - s), top, QPointF(top.x() + s, top.y() + s)]))


class LifelinePainter(ShapePainter):
    """Linha de vida de sequência (``shape=umlLifeline``)."""

    @staticmethod
    def head(r: QRectF, style: Style) -> QRectF:
        size = style.float("size", 40.0)
        if style.get("participant"):
            size = min(r.width() * 2, 40.0) if style.get("participant") != "umlActor" else 40.0
        return QRectF(r.left(), r.top(), r.width(), min(size, r.height()))

    def hit_path(self, r: QRectF, style: Style) -> QPainterPath:
        head = self.head(r, style)
        path = QPainterPath()
        path.addRect(head)
        cx = r.center().x()
        path.addRect(QRectF(cx - 6, head.bottom(), 12, r.bottom() - head.bottom()))
        return path

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        head = self.head(r, style)
        participant = style.get("participant")
        if participant == "umlActor":
            figure = QRectF(head.center().x() - 10, head.top(), 20, head.height())
            draw_actor(p, figure, paint)
        elif participant == "umlBoundary":
            draw_boundary(p, _centered(head, 50, head.height()), paint)
        elif participant == "umlEntity":
            draw_entity(p, _centered(head, head.height(), head.height()), paint)
        elif participant == "umlControl":
            draw_control(p, _centered(head, head.height(), head.height()), paint)
        else:
            p.setPen(paint.pen())
            p.setBrush(paint.brush())
            p.drawRect(head)
        line_pen = paint.pen()
        line_pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(line_pen)
        cx = r.center().x()
        p.drawLine(QLineF(cx, head.bottom(), cx, r.bottom()))

    def label_rect(self, r: QRectF, style: Style) -> QRectF:
        head = self.head(r, style)
        if style.get("participant"):
            return QRectF(r.left() - 40, head.top(), r.width() + 80, head.height())
        return head


class FramePainter(ShapePainter):
    """Moldura UML (``shape=umlFrame``): fragmentos combinados, sd, ref, act."""

    filled_by_default = False

    @staticmethod
    def tab(r: QRectF, style: Style) -> QRectF:
        return QRectF(r.left(), r.top(), min(style.float("width", 60.0), r.width()),
                      min(style.float("height", 30.0), r.height()))

    def hit_path(self, r: QRectF, style: Style) -> QPainterPath:
        outline = QPainterPath()
        outline.addRect(r)
        inner = QPainterPath()
        inner.addRect(r.adjusted(6, 6, -6, -6))
        border = outline.subtracted(inner)
        tab = QPainterPath()
        tab.addRect(self.tab(r, style))
        return border.united(tab)

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        t = self.tab(r, style)
        cut = min(10.0, t.height() / 2)
        tab_poly = QPolygonF([t.topLeft(), t.topRight(), QPointF(t.right(), t.bottom() - cut),
                              QPointF(t.right() - cut, t.bottom()), t.bottomLeft()])
        p.setPen(paint.pen())
        p.setBrush(QBrush(paint.fill) if paint.fill is not None else QBrush(QColor("#FFFFFF")))
        p.drawPolygon(tab_poly)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(r)

    def label_rect(self, r: QRectF, style: Style) -> QRectF:
        return self.tab(r, style)


class RequiredInterfacePainter(ShapePainter):
    filled_by_default = False

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        p.setPen(paint.pen())
        p.setBrush(Qt.BrushStyle.NoBrush)
        arc = QRectF(r.left() - r.width(), r.top(), r.width() * 2, r.height())
        p.drawArc(arc, 90 * 16, -180 * 16)


class SendSignalPainter(ShapePainter):
    def path(self, r: QRectF, style: Style) -> QPainterPath:
        tip = min(r.height() / 2, r.width() / 3)
        return _polygon([r.topLeft(), QPointF(r.right() - tip, r.top()), QPointF(r.right(), r.center().y()),
                         QPointF(r.right() - tip, r.bottom()), r.bottomLeft()])


class AcceptEventPainter(ShapePainter):
    def path(self, r: QRectF, style: Style) -> QPainterPath:
        notch = min(r.height() / 2, r.width() / 3)
        return _polygon([r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft(),
                         QPointF(r.left() + notch, r.center().y())])


class ImagePainter(ShapePainter):
    filled_by_default = False

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        pen = QPen(QColor("#9AA3B5"), 1, Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(QBrush(QColor(240, 242, 248)))
        p.drawRect(r)
        p.drawLine(QLineF(r.topLeft(), r.bottomRight()))
        p.drawLine(QLineF(r.topRight(), r.bottomLeft()))


# =============================================================================== BPMN
def _envelope(p: QPainter, r: QRectF, filled: bool, color: QColor) -> None:
    p.setBrush(QBrush(color) if filled else QBrush(QColor("#FFFFFF")))
    p.drawRect(r)
    pen = p.pen()
    if filled:
        p.setPen(QPen(QColor("#FFFFFF"), pen.widthF()))
    p.drawPolyline(QPolygonF([r.topLeft(), QPointF(r.center().x(), r.top() + r.height() * 0.55), r.topRight()]))
    p.setPen(pen)


class BpmnEventPainter(EllipsePainter):
    """Eventos BPMN (``shape=mxgraph.bpmn.event``): início, intermediário, borda e fim."""

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        outline = style.get("outline", "standard") or "standard"
        symbol = style.get("symbol", "general") or "general"
        pen = paint.pen()
        stroke = paint.stroke or QColor("#000000")
        if outline == "end":
            pen.setWidthF(max(paint.stroke_width * 3, 3.0))
        p.setPen(pen)
        p.setBrush(paint.brush())
        p.drawEllipse(r)
        if outline in ("catching", "throwing", "boundInt", "boundNonint", "eventInt", "eventNonint"):
            inner_pen = paint.pen()
            if outline in ("boundNonint", "eventNonint"):
                apply_dash(inner_pen, None)
            p.setPen(inner_pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(r.adjusted(3, 3, -3, -3))
        filled = outline in ("throwing", "end")
        p.setPen(QPen(stroke, max(paint.stroke_width, 1.2)))
        self._symbol(p, r, symbol, filled, stroke)

    @staticmethod
    def _symbol(p: QPainter, r: QRectF, symbol: str, filled: bool, color: QColor) -> None:
        c = r.center()
        s = min(r.width(), r.height())
        if symbol == "message":
            _envelope(p, QRectF(c.x() - s * 0.24, c.y() - s * 0.16, s * 0.48, s * 0.32), filled, color)
        elif symbol == "timer":
            clock = QRectF(c.x() - s * 0.28, c.y() - s * 0.28, s * 0.56, s * 0.56)
            p.setBrush(QBrush(QColor("#FFFFFF")))
            p.drawEllipse(clock)
            p.drawLine(QLineF(c, QPointF(c.x(), c.y() - s * 0.2)))
            p.drawLine(QLineF(c, QPointF(c.x() + s * 0.14, c.y())))
        elif symbol == "error":
            pts = [QPointF(c.x() - s * 0.22, c.y() + s * 0.22), QPointF(c.x() - s * 0.08, c.y() - s * 0.2),
                   QPointF(c.x() + s * 0.04, c.y() + s * 0.06), QPointF(c.x() + s * 0.22, c.y() - s * 0.22),
                   QPointF(c.x() + s * 0.08, c.y() + s * 0.2), QPointF(c.x() - s * 0.04, c.y() - s * 0.06)]
            p.setBrush(QBrush(color) if filled else Qt.BrushStyle.NoBrush)
            p.drawPolygon(QPolygonF(pts))
        elif symbol == "terminate":
            p.setBrush(QBrush(color))
            p.drawEllipse(c, s * 0.26, s * 0.26)
        elif symbol == "signal":
            p.setBrush(QBrush(color) if filled else Qt.BrushStyle.NoBrush)
            p.drawPolygon(QPolygonF([QPointF(c.x(), c.y() - s * 0.24), QPointF(c.x() + s * 0.22, c.y() + s * 0.16),
                                     QPointF(c.x() - s * 0.22, c.y() + s * 0.16)]))
        elif symbol == "escalation":
            p.setBrush(QBrush(color) if filled else Qt.BrushStyle.NoBrush)
            p.drawPolygon(QPolygonF([QPointF(c.x(), c.y() - s * 0.24), QPointF(c.x() + s * 0.16, c.y() + s * 0.2),
                                     c, QPointF(c.x() - s * 0.16, c.y() + s * 0.2)]))
        elif symbol == "conditional":
            box = QRectF(c.x() - s * 0.18, c.y() - s * 0.22, s * 0.36, s * 0.44)
            p.setBrush(QBrush(QColor("#FFFFFF")))
            p.drawRect(box)
            for i in range(1, 4):
                y = box.top() + box.height() * i / 4
                p.drawLine(QLineF(box.left() + 3, y, box.right() - 3, y))
        elif symbol == "cancel":
            d = s * 0.18
            p.drawLine(QLineF(c.x() - d, c.y() - d, c.x() + d, c.y() + d))
            p.drawLine(QLineF(c.x() + d, c.y() - d, c.x() - d, c.y() + d))
        elif symbol == "link":
            p.setBrush(QBrush(color) if filled else Qt.BrushStyle.NoBrush)
            p.drawPolygon(QPolygonF([QPointF(c.x() - s * 0.22, c.y() - s * 0.08), QPointF(c.x(), c.y() - s * 0.08),
                                     QPointF(c.x(), c.y() - s * 0.2), QPointF(c.x() + s * 0.24, c.y()),
                                     QPointF(c.x(), c.y() + s * 0.2), QPointF(c.x(), c.y() + s * 0.08),
                                     QPointF(c.x() - s * 0.22, c.y() + s * 0.08)]))


class BpmnGatewayPainter(RhombusPainter):
    """Gateways BPMN (``shape=mxgraph.bpmn.gateway2``)."""

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        super().paint(p, r, style, paint)
        kind = style.get("gwType") or style.get("symbol") or "exclusive"
        stroke = paint.stroke or QColor("#000000")
        c = r.center()
        s = min(r.width(), r.height())
        pen = QPen(stroke, max(paint.stroke_width * 3, 3.0), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        d = s * 0.16
        if kind == "exclusive":
            p.drawLine(QLineF(c.x() - d, c.y() - d, c.x() + d, c.y() + d))
            p.drawLine(QLineF(c.x() + d, c.y() - d, c.x() - d, c.y() + d))
        elif kind == "parallel":
            p.drawLine(QLineF(c.x(), c.y() - d * 1.3, c.x(), c.y() + d * 1.3))
            p.drawLine(QLineF(c.x() - d * 1.3, c.y(), c.x() + d * 1.3, c.y()))
        elif kind == "inclusive":
            p.drawEllipse(c, d * 1.3, d * 1.3)
        elif kind == "complex":
            for angle in (0, 45, 90, 135):
                line = QLineF.fromPolar(d * 1.4, angle)
                line.translate(c)
                p.drawLine(QLineF(c - (line.p2() - c), line.p2()))
        elif kind in ("eventBased", "exclusiveEvent", "parallelEvent"):
            p.setPen(QPen(stroke, max(paint.stroke_width, 1.2)))
            p.drawEllipse(c, s * 0.24, s * 0.24)
            p.drawEllipse(c, s * 0.19, s * 0.19)
            k = s * 0.11
            pts = [QPointF(c.x() + k * math.cos(math.radians(a)), c.y() + k * math.sin(math.radians(a)))
                   for a in (-90, -18, 54, 126, 198)]
            p.drawPolygon(QPolygonF(pts))


class BpmnTaskPainter(RectanglePainter):
    """Tarefas BPMN (``shape=mxgraph.bpmn.task``) com marcador de tipo e de subprocesso."""

    def path(self, r: QRectF, style: Style) -> QPainterPath:
        path = QPainterPath()
        if (style.get("rectStyle") or "rounded") == "rounded":
            radius = min(style.float("size", 10.0), r.width() / 4, r.height() / 4)
            path.addRoundedRect(r, radius, radius)
        else:
            path.addRect(r)
        return path

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        super().paint(p, r, style, paint)
        stroke = paint.stroke or QColor("#000000")
        p.setPen(QPen(stroke, 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        icon = QRectF(r.left() + 6, r.top() + 6, 18, 14)
        marker = style.get("taskMarker", "abstract")
        if marker == "user":
            p.drawEllipse(QRectF(icon.center().x() - 4, icon.top() - 2, 8, 8))
            body = QPainterPath()
            body.moveTo(icon.left() + 2, icon.bottom() + 2)
            body.quadTo(icon.center().x(), icon.top() + 3, icon.right() - 2, icon.bottom() + 2)
            body.closeSubpath()
            p.drawPath(body)
        elif marker == "service":
            gear = QRectF(icon.left(), icon.top() - 2, 16, 16)
            p.drawEllipse(gear)
            p.drawEllipse(gear.adjusted(5, 5, -5, -5))
            for angle in range(0, 360, 45):
                line = QLineF.fromPolar(10, angle)
                line.translate(gear.center())
                inner = QLineF.fromPolar(8, angle)
                inner.translate(gear.center())
                p.drawLine(QLineF(inner.p2(), line.p2()))
        elif marker in ("send", "receive"):
            _envelope(p, QRectF(icon.left(), icon.top(), 18, 12), marker == "send", stroke)
        elif marker == "script":
            page = QRectF(icon.left() + 2, icon.top() - 2, 14, 18)
            p.drawRect(page)
            for i in range(1, 4):
                y = page.top() + page.height() * i / 4
                p.drawLine(QLineF(page.left() + 3, y, page.right() - 3, y))
        elif marker == "manual":
            hand = QPainterPath()
            hand.moveTo(icon.left(), icon.center().y())
            hand.lineTo(icon.left() + 6, icon.top())
            hand.lineTo(icon.right(), icon.top())
            hand.lineTo(icon.right(), icon.top() + 4)
            hand.lineTo(icon.left() + 8, icon.top() + 4)
            hand.lineTo(icon.right(), icon.top() + 8)
            hand.lineTo(icon.right() - 2, icon.bottom())
            hand.lineTo(icon.left(), icon.bottom())
            hand.closeSubpath()
            p.drawPath(hand)
        elif marker == "businessRule":
            table = QRectF(icon.left(), icon.top(), 18, 13)
            p.drawRect(table)
            p.setBrush(QBrush(QColor(0, 0, 0, 60)))
            p.drawRect(QRectF(table.left(), table.top(), table.width(), 4))
            p.drawLine(QLineF(table.left(), table.top() + 8.5, table.right(), table.top() + 8.5))
            p.drawLine(QLineF(table.left() + 6, table.top() + 4, table.left() + 6, table.bottom()))
        p.setBrush(Qt.BrushStyle.NoBrush)
        bottom = r.bottom() - 4
        if style.flag("isLoopSub"):
            box = QRectF(r.center().x() - 7, bottom - 14, 14, 14)
            p.drawRect(box)
            p.drawLine(QLineF(box.center().x(), box.top() + 3, box.center().x(), box.bottom() - 3))
            p.drawLine(QLineF(box.left() + 3, box.center().y(), box.right() - 3, box.center().y()))
        if style.flag("isLoopStandard"):
            p.drawArc(QRectF(r.center().x() - 7, bottom - 14, 14, 14), 120 * 16, -300 * 16)
        if style.flag("isLoopMultiSeq"):
            for i in range(3):
                y = bottom - 12 + i * 5
                p.drawLine(QLineF(r.center().x() - 6, y, r.center().x() + 6, y))
        if style.flag("isLoopMultiParallel"):
            for i in range(3):
                x = r.center().x() - 5 + i * 5
                p.drawLine(QLineF(x, bottom - 13, x, bottom - 1))


class DoubleEllipsePainter(EllipsePainter):
    always_double = True


# =============================================================================== registro
_RECT = RectanglePainter()
_REGISTRY: dict[str, ShapePainter] = {
    "rectangle": _RECT,
    "label": _RECT,
    "rounded": _RECT,
    "ellipse": EllipsePainter(),
    "doubleEllipse": DoubleEllipsePainter(),
    "ext": _RECT,
    "mxgraph.bpmn.event": BpmnEventPainter(),
    "mxgraph.bpmn.shape": BpmnEventPainter(),
    "mxgraph.bpmn.gateway2": BpmnGatewayPainter(),
    "mxgraph.bpmn.task": BpmnTaskPainter(),
    "mxgraph.bpmn.data": NotePainter(),
    "rhombus": RhombusPainter(),
    "triangle": TrianglePainter(),
    "hexagon": HexagonPainter(),
    "parallelogram": ParallelogramPainter(),
    "document": DocumentPainter(),
    "process": ProcessPainter(),
    "partialRectangle": PartialRectanglePainter(),
    "text": TextPainter(),
    "edgeLabel": TextPainter(),
    "group": InvisiblePainter(),
    "line": LinePainter(),
    "swimlane": SwimlanePainter(),
    "umlActor": ActorPainter(),
    "actor": ActorPainter(),
    "folder": FolderPainter(),
    "note": NotePainter(),
    "note2": NotePainter(),
    "module": ModulePainter(),
    "component": ModulePainter(legacy=True),
    "cube": CubePainter(),
    "cylinder": CylinderPainter(),
    "cylinder3": CylinderPainter(),
    "datastore": CylinderPainter(),
    "startState": StartStatePainter(),
    "endState": EndStatePainter(),
    "sumEllipse": SumEllipsePainter(),
    "umlDestroy": DestroyPainter(),
    "umlBoundary": BoundaryPainter(),
    "umlEntity": EntityPainter(),
    "umlControl": ControlPainter(),
    "umlLifeline": LifelinePainter(),
    "umlFrame": FramePainter(),
    "requiredInterface": RequiredInterfacePainter(),
    "providedRequiredInterface": EllipsePainter(),
    "lollipop": EllipsePainter(),
    "mxgraph.sysml.sendSigAct": SendSignalPainter(),
    "mxgraph.sysml.accEvent": AcceptEventPainter(),
    "image": ImagePainter(),
}


def painter_for(style: Style) -> ShapePainter:
    shape = style.shape
    if is_stencil(shape):
        # Importação tardia: ``stencils`` usa as classes deste módulo.
        from konektron.ui.canvas.stencils import StencilPainter

        return _REGISTRY.setdefault("stencil", StencilPainter())
    if style.has_name("image") or shape == "image":
        return _REGISTRY["image"]
    if shape == "rectangle" and style.has_name("text"):
        return _REGISTRY["text"]
    return _REGISTRY.get(shape, _RECT)


# =============================================================================== utilidades
def _polygon(points: list[QPointF]) -> QPainterPath:
    path = QPainterPath()
    path.addPolygon(QPolygonF(points))
    path.closeSubpath()
    return path


def _arc_radius(r: QRectF, style: Style, default_percent: float) -> float:
    arc = style.float("arcSize", default_percent)
    if style.flag("absoluteArcSize"):
        return min(arc / 2, r.width() / 2, r.height() / 2)
    return min(r.width(), r.height()) * arc / 100.0


def _square_in(r: QRectF) -> QRectF:
    side = min(r.width(), r.height())
    return QRectF(r.center().x() - side / 2, r.center().y() - side / 2, side, side)


def _centered(r: QRectF, w: float, h: float) -> QRectF:
    return QRectF(r.center().x() - w / 2, r.top() + (r.height() - h) / 2, w, h)
