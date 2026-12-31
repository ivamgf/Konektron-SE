"""Desenho de stencils embutidos do draw.io (``shape=stencil(...)``)."""

from __future__ import annotations

import logging
import math
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QTransform

from konektron.domain.exceptions import InvalidDiagramError
from konektron.domain.stencil import decode
from konektron.domain.style import Style
from konektron.ui.canvas.shapes import Paint, ShapePainter, apply_dash, parse_color

log = logging.getLogger(__name__)
_CAPS = {"round": Qt.PenCapStyle.RoundCap, "square": Qt.PenCapStyle.SquareCap}
_JOINS = {"round": Qt.PenJoinStyle.RoundJoin, "bevel": Qt.PenJoinStyle.BevelJoin}


@dataclass(frozen=True, slots=True)
class Stencil:
    width: float
    height: float
    fixed_aspect: bool
    commands: tuple[ET.Element, ...]


@lru_cache(maxsize=512)
def load_stencil(shape: str) -> Stencil | None:
    """Lê o stencil (com cache). ``None`` se o conteúdo for inválido: vira um retângulo."""
    try:
        text = decode(shape)
        if "<!DOCTYPE" in text or "<!ENTITY" in text:
            raise InvalidDiagramError("Stencil com DTD não é aceito.")
        root = ET.fromstring(text)
        commands = [c for part in ("background", "foreground") for c in root.iterfind(f"{part}/*")]
        width, height = float(root.get("w", "100")), float(root.get("h", "100"))
        if not (width > 0 and height > 0):
            raise InvalidDiagramError("Stencil sem tamanho.")
        return Stencil(width, height, root.get("aspect") == "fixed", tuple(commands))
    except (InvalidDiagramError, ET.ParseError, ValueError) as exc:
        log.warning("Stencil ignorado: %s", exc)
        return None


def _n(node: ET.Element, name: str, default: float = 0.0) -> float:
    try:
        return float(node.get(name, default))
    except ValueError:
        return default


@dataclass(slots=True)
class _State:
    pen: QPen
    fill: QColor | None
    font_color: QColor
    font_size: float = 12.0
    bold: bool = False
    dash: tuple[float, ...] = ()
    dashed: bool = False

    def copy(self) -> _State:
        return _State(QPen(self.pen), self.fill, self.font_color, self.font_size, self.bold, self.dash, self.dashed)


class StencilPainter(ShapePainter):
    """Interpreta os comandos de desenho do mxGraph (path, rect, ellipse, text…)."""

    def paint(self, p: QPainter, r: QRectF, style: Style, paint: Paint) -> None:
        stencil = load_stencil(style.shape)
        if stencil is None:
            super().paint(p, r, style, paint)
            return
        p.save()
        p.translate(r.center())
        p.scale(-1 if style.flag("flipH") else 1, -1 if style.flag("flipV") else 1)
        direction = style.get("direction")
        p.rotate({"south": 90, "west": 180, "north": 270}.get(direction or "", 0))
        w, h = (r.height(), r.width()) if direction in ("south", "north") else (r.width(), r.height())
        sx, sy = w / stencil.width, h / stencil.height
        if stencil.fixed_aspect:
            sx = sy = min(sx, sy)
        to_shape = QTransform(sx, 0, 0, sy, -stencil.width * sx / 2, -stencil.height * sy / 2)
        self._run(p, stencil, to_shape, min(sx, sy), paint)
        p.restore()

    def _run(self, p: QPainter, stencil: Stencil, tr: QTransform, scale: float, paint: Paint) -> None:
        pen = paint.pen()
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        state = _State(pen, paint.fill, paint.font_color, dashed=paint.dashed)
        stack: list[_State] = []
        path = QPainterPath()
        for node in stencil.commands:
            tag = node.tag
            if tag == "path":
                path = self._path(node)
            elif tag == "rect":
                path = QPainterPath()
                path.addRect(_n(node, "x"), _n(node, "y"), _n(node, "w"), _n(node, "h"))
            elif tag == "roundrect":
                path = QPainterPath()
                w, h = _n(node, "w"), _n(node, "h")
                radius = min(w, h) * (_n(node, "arcsize") or 15.0) / 100
                path.addRoundedRect(_n(node, "x"), _n(node, "y"), w, h, radius, radius)
            elif tag == "ellipse":
                path = QPainterPath()
                path.addEllipse(_n(node, "x"), _n(node, "y"), _n(node, "w"), _n(node, "h"))
            elif tag in ("stroke", "fill", "fillstroke"):
                has_fill = tag != "stroke" and state.fill is not None
                p.setBrush(QBrush(state.fill) if has_fill else QBrush(Qt.BrushStyle.NoBrush))
                p.setPen(QPen(Qt.PenStyle.NoPen) if tag == "fill" else state.pen)
                p.drawPath(tr.map(path))
            elif tag == "text":
                self._text(p, node, tr, scale, state)
            elif tag == "save":
                stack.append(state.copy())
            elif tag == "restore" and stack:
                state = stack.pop()
            elif tag == "strokewidth":
                factor = 1.0 if node.get("fixed") == "1" else scale
                state.pen.setWidthF(_n(node, "width", 1.0) * factor)
            elif tag == "strokecolor" and state.pen.style() != Qt.PenStyle.NoPen:
                state.pen.setColor(parse_color(node.get("color"), "#000000") or QColor(0, 0, 0, 0))
            elif tag == "fillcolor":
                state.fill = parse_color(node.get("color"), "none")
            elif tag == "fontcolor":
                state.font_color = parse_color(node.get("color"), "#000000") or state.font_color
            elif tag == "fontsize":
                state.font_size = _n(node, "size", 12.0)
            elif tag == "fontstyle":
                state.bold = bool(int(_n(node, "style")) & 1)
            elif tag == "linecap":
                state.pen.setCapStyle(_CAPS.get(node.get("cap", ""), Qt.PenCapStyle.FlatCap))
            elif tag == "linejoin":
                state.pen.setJoinStyle(_JOINS.get(node.get("join", ""), Qt.PenJoinStyle.MiterJoin))
            elif tag in ("dashed", "dashpattern") and state.pen.style() != Qt.PenStyle.NoPen:
                if tag == "dashed":
                    state.dashed = node.get("dashed") == "1"
                else:
                    state.dash = tuple(max(float(v), 0.1) for v in re.findall(r"[\d.]+", node.get("pattern", "")))
                if state.dashed:
                    dash = state.dash if len(state.dash) % 2 == 0 else state.dash * 2
                    apply_dash(state.pen, list(dash) or None)
                else:
                    state.pen.setStyle(Qt.PenStyle.SolidLine)

    @staticmethod
    def _path(node: ET.Element) -> QPainterPath:
        path = QPainterPath()
        for step in node:
            tag = step.tag
            if tag == "move":
                path.moveTo(_n(step, "x"), _n(step, "y"))
            elif tag == "line":
                path.lineTo(_n(step, "x"), _n(step, "y"))
            elif tag == "quad":
                path.quadTo(_n(step, "x1"), _n(step, "y1"), _n(step, "x2"), _n(step, "y2"))
            elif tag == "curve":
                path.cubicTo(_n(step, "x1"), _n(step, "y1"), _n(step, "x2"), _n(step, "y2"),
                             _n(step, "x3"), _n(step, "y3"))
            elif tag == "arc":
                svg_arc(path, _n(step, "rx"), _n(step, "ry"), _n(step, "x-axis-rotation"),
                        step.get("large-arc-flag") == "1", step.get("sweep-flag") == "1",
                        _n(step, "x"), _n(step, "y"))
            elif tag == "close":
                path.closeSubpath()
        return path

    @staticmethod
    def _text(p: QPainter, node: ET.Element, tr: QTransform, scale: float, state: _State) -> None:
        text = node.get("str", "")
        font = QFont("Helvetica")
        font.setPixelSize(max(1, round(state.font_size * scale)))
        font.setBold(state.bold)
        metrics = QFontMetricsF(font)
        at = tr.map(QPointF(_n(node, "x"), _n(node, "y")))
        width = metrics.horizontalAdvance(text)
        x = at.x() - {"left": 0.0, "right": width}.get(node.get("align", "left"), width / 2)
        baseline = {"top": metrics.ascent(), "bottom": -metrics.descent()}.get(
            node.get("valign", "top"), (metrics.ascent() - metrics.descent()) / 2)
        p.setFont(font)
        p.setPen(state.font_color)
        p.drawText(QPointF(x, at.y() + baseline), text)


def svg_arc(path: QPainterPath, rx: float, ry: float, rotation: float, large: bool, sweep: bool,
            x: float, y: float) -> None:
    """Arco elíptico do SVG (extremos → centro, conforme o apêndice B.2.4 do SVG 2)."""
    start = path.currentPosition()
    rx, ry = abs(rx), abs(ry)
    if rx < 1e-9 or ry < 1e-9 or (abs(start.x() - x) < 1e-9 and abs(start.y() - y) < 1e-9):
        path.lineTo(x, y)
        return
    phi = math.radians(rotation)
    cos, sin = math.cos(phi), math.sin(phi)
    dx, dy = (start.x() - x) / 2, (start.y() - y) / 2
    x1, y1 = cos * dx + sin * dy, -sin * dx + cos * dy
    ratio = (x1 / rx) ** 2 + (y1 / ry) ** 2
    if ratio > 1:
        rx, ry = rx * math.sqrt(ratio), ry * math.sqrt(ratio)
    denominator = (rx * y1) ** 2 + (ry * x1) ** 2
    factor = math.sqrt(max(0.0, (rx * ry) ** 2 / denominator - 1)) * (-1 if large == sweep else 1)
    cx1, cy1 = factor * rx * y1 / ry, -factor * ry * x1 / rx
    begin = math.atan2((y1 - cy1) / ry, (x1 - cx1) / rx)
    delta = math.atan2((-y1 - cy1) / ry, (-x1 - cx1) / rx) - begin
    if sweep and delta < 0:
        delta += 2 * math.pi
    elif not sweep and delta > 0:
        delta -= 2 * math.pi
    cx = cos * cx1 - sin * cy1 + (start.x() + x) / 2
    cy = sin * cx1 + cos * cy1 + (start.y() + y) / 2
    steps = max(1, math.ceil(abs(delta) / (math.pi / 2)))
    step = delta / steps
    k = 4 / 3 * math.tan(step / 4)

    def at(ux: float, uy: float) -> QPointF:
        return QPointF(cx + cos * rx * ux - sin * ry * uy, cy + sin * rx * ux + cos * ry * uy)

    for i in range(steps):
        a, b = begin + i * step, begin + (i + 1) * step
        path.cubicTo(at(math.cos(a) - k * math.sin(a), math.sin(a) + k * math.cos(a)),
                     at(math.cos(b) + k * math.sin(b), math.sin(b) - k * math.cos(b)),
                     at(math.cos(b), math.sin(b)))
