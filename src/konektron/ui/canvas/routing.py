"""Traçado das ligações (arestas): pontos de conexão, rotas ortogonais e pontas de seta."""

from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF

from konektron.domain.stencil import oriented
from konektron.domain.style import Style

_ORTHOGONAL = frozenset(
    {"orthogonalEdgeStyle", "elbowEdgeStyle", "entityRelationEdgeStyle", "segmentEdgeStyle", "sideToSideEdgeStyle",
     "topToBottomEdgeStyle"}
)


@dataclass(slots=True)
class Terminal:
    """Um elemento ligado à aresta, em coordenadas da cena."""

    rect: QRectF
    outline: QPainterPath
    perimeter: str = ""  # "lifeline" | "orthogonal" | ""
    pin_style: Style | None = None  # estilo do elemento quando ele tem pinos fixos (circuitos)

    @property
    def center(self) -> QPointF:
        return self.rect.center()


def is_orthogonal(style: Style) -> bool:
    return (style.get("edgeStyle") or "") in _ORTHOGONAL


def port(terminal: Terminal, style: Style, prefix: str) -> QPointF | None:
    """Ponto fixo de conexão (``exitX/exitY`` ou ``entryX/entryY``)."""
    x = style.get(f"{prefix}X")
    y = style.get(f"{prefix}Y")
    if x is None or y is None:
        return None
    try:
        fx, fy = float(x), float(y)
    except ValueError:
        return None
    r = terminal.rect
    if terminal.pin_style is not None:
        fx, fy = oriented(fx, fy, terminal.pin_style)
    return QPointF(
        r.left() + r.width() * fx + style.float(f"{prefix}Dx", 0.0),
        r.top() + r.height() * fy + style.float(f"{prefix}Dy", 0.0),
    )


def perimeter_point(terminal: Terminal, toward: QPointF) -> QPointF:
    """Onde a linha que sai do centro em direção a ``toward`` cruza o contorno."""
    r = terminal.rect
    if terminal.perimeter == "lifeline":
        y = min(max(toward.y(), r.top()), r.bottom())
        return QPointF(r.center().x(), y)
    if terminal.perimeter == "orthogonal":
        y = min(max(toward.y(), r.top()), r.bottom())
        if toward.x() < r.left():
            return QPointF(r.left(), y)
        if toward.x() > r.right():
            return QPointF(r.right(), y)
        return QPointF(min(max(toward.x(), r.left()), r.right()),
        r.top() if toward.y() < r.center().y() else r.bottom())

    center = r.center()
    dx, dy = toward.x() - center.x(), toward.y() - center.y()
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return center
    reach = math.hypot(r.width(), r.height()) + 2
    far = QPointF(center.x() + dx / length * reach, center.y() + dy / length * reach)
    outline = terminal.outline if not terminal.outline.isEmpty() else _rect_path(r)
    lo, hi = 0.0, 1.0
    for _ in range(22):
        mid = (lo + hi) / 2
        point = QPointF(center.x() + (far.x() - center.x()) * mid, center.y() + (far.y() - center.y()) * mid)
        if outline.contains(point):
            lo = mid
        else:
            hi = mid
    return QPointF(center.x() + (far.x() - center.x()) * hi, center.y() + (far.y() - center.y()) * hi)


def compute_route(
    style: Style,
    source: Terminal | None,
    target: Terminal | None,
    waypoints: list[QPointF],
    source_point: QPointF | None,
    target_point: QPointF | None,
) -> list[QPointF]:
    """Calcula a polilinha da aresta (do ponto de saída ao de chegada)."""
    s_port = port(source, style, "exit") if source else None
    t_port = port(target, style, "entry") if target else None

    def reference(term: Terminal | None, fixed: QPointF | None, loose: QPointF | None) -> QPointF:
        if fixed is not None:
            return fixed
        if term is not None:
            return term.center
        return loose if loose is not None else QPointF()

    s_ref = reference(source, s_port, source_point)
    t_ref = reference(target, t_port, target_point)

    # Em linhas de vida a altura vem da outra ponta (mensagens horizontais).
    if source is not None and source.perimeter in ("lifeline", "orthogonal") and s_port is None:
        y = _hint_y(t_port, target_point, target, source_point)
        if y is not None:
            s_ref = QPointF(s_ref.x(), y)
    if target is not None and target.perimeter in ("lifeline", "orthogonal") and t_port is None:
        y = _hint_y(s_port, source_point, source, target_point)
        if y is not None:
            t_ref = QPointF(t_ref.x(), y)

    if is_orthogonal(style) and not waypoints and source is not None and target is not None:
        return _elbow(style, source, target, s_port, t_port)

    first = waypoints[0] if waypoints else t_ref
    last = waypoints[-1] if waypoints else s_ref
    if s_port is not None:
        start = s_port
    elif source is not None:
        toward = first if source.perimeter == "" else QPointF(first.x(), s_ref.y())
        start = perimeter_point(source, toward)
    else:
        start = source_point or QPointF()
    if t_port is not None:
        end = t_port
    elif target is not None:
        if target.perimeter == "":
            toward = last
        elif waypoints:
            toward = last
        elif target_point is None and source_point is None:
            toward = QPointF(start.x(), start.y())  # mensagem horizontal a partir da origem
        else:
            toward = QPointF(last.x(), t_ref.y())
        end = perimeter_point(target, toward)
    else:
        end = target_point or QPointF()

    points = [start, *waypoints, end]
    if is_orthogonal(style):
        points = _orthogonalize(points)
    return points


def _hint_y(port_pt: QPointF | None, loose: QPointF | None, other: Terminal | None,
            own_loose: QPointF | None) -> float | None:
    if port_pt is not None:
        return port_pt.y()
    if own_loose is not None:
        return own_loose.y()
    if loose is not None:
        return loose.y()
    if other is not None and other.perimeter == "":
        return other.center.y()
    return None


def _elbow(style: Style, s: Terminal, t: Terminal, s_port: QPointF | None, t_port: QPointF | None) -> list[QPointF]:
    s_dir, t_dir = _pin_direction(s, s_port), _pin_direction(t, t_port)
    if s_port is not None and t_port is not None and s_dir is not None and t_dir is not None:
        return _pin_route(s_port, s_dir, t_port, t_dir)
    sc, tc = s.center, t.center
    horizontal = _side_by_side(s.rect, t.rect)
    if s_dir is not None and s_port is not None and t_port is None:
        return _pin_route(s_port, s_dir, *_facing_side(t.rect, sc, horizontal))
    if t_dir is not None and t_port is not None and s_port is None:
        return _pin_route(*_facing_side(s.rect, tc, horizontal), t_port, t_dir)
    if style.get("elbow") == "vertical":
        horizontal = False
    elif style.get("elbow") == "horizontal":
        horizontal = True
    if horizontal:
        start = s_port or QPointF(s.rect.right() if tc.x() >= sc.x() else s.rect.left(), sc.y())
        end = t_port or QPointF(t.rect.left() if tc.x() >= sc.x() else t.rect.right(), tc.y())
        if abs(start.y() - end.y()) < 0.5:
            return [start, end]
        mid = (start.x() + end.x()) / 2
        return [start, QPointF(mid, start.y()), QPointF(mid, end.y()), end]
    start = s_port or QPointF(sc.x(), s.rect.bottom() if tc.y() >= sc.y() else s.rect.top())
    end = t_port or QPointF(tc.x(), t.rect.top() if tc.y() >= sc.y() else t.rect.bottom())
    if abs(start.x() - end.x()) < 0.5:
        return [start, end]
    mid = (start.y() + end.y()) / 2
    return [start, QPointF(start.x(), mid), QPointF(end.x(), mid), end]


def _side_by_side(a: QRectF, b: QRectF) -> bool:
    """Se a ligação sai pelos lados (``True``) ou por cima/baixo.

    Vale o maior espaço livre entre os dois; assim um bloco largo (ex.: barramento) liga por baixo
    mesmo quando os centros estão longe na horizontal.
    """
    gap_x = max(a.left() - b.right(), b.left() - a.right())
    gap_y = max(a.top() - b.bottom(), b.top() - a.bottom())
    if gap_x < 0 and gap_y < 0:  # sobrepostos
        d = b.center() - a.center()
        return abs(d.x()) >= abs(d.y())
    return gap_x >= gap_y


def _facing_side(rect: QRectF, other: QPointF, horizontal: bool) -> tuple[QPointF, tuple[int, int]]:
    """Meio do lado de ``rect`` voltado para ``other`` e a direção para fora dele."""
    c = rect.center()
    if horizontal:
        return (QPointF(rect.right(), c.y()), (1, 0)) if other.x() >= c.x() else (QPointF(rect.left(), c.y()), (-1, 0))
    return (QPointF(c.x(), rect.bottom()), (0, 1)) if other.y() >= c.y() else (QPointF(c.x(), rect.top()), (0, -1))


def _pin_direction(terminal: Terminal, point: QPointF | None) -> tuple[int, int] | None:
    """Para que lado o fio sai do pino (o lado da forma em que ele está)."""
    if terminal.pin_style is None or point is None:
        return None
    r = terminal.rect
    distances = {(-1, 0): point.x() - r.left(), (1, 0): r.right() - point.x(),
                 (0, -1): point.y() - r.top(), (0, 1): r.bottom() - point.y()}
    return min(distances, key=lambda d: distances[d])


def _pin_route(a: QPointF, a_dir: tuple[int, int], b: QPointF, b_dir: tuple[int, int],
               stub: float = 15.0) -> list[QPointF]:
    """Fio ortogonal entre dois pinos, saindo de cada um para fora do componente."""
    def ahead(p: QPointF, d: tuple[int, int], q: QPointF) -> float:
        return (q.x() - p.x()) * d[0] + (q.y() - p.y()) * d[1]

    if (abs(a.x() - b.x()) < 0.5 or abs(a.y() - b.y()) < 0.5) and ahead(a, a_dir, b) >= 0 and ahead(b, b_dir, a) >= 0:
        aligned = abs(a.y() - b.y()) < 0.5 if a_dir[0] else abs(a.x() - b.x()) < 0.5
        if aligned and bool(a_dir[0]) == bool(b_dir[0]):
            return [a, b]
    a1 = QPointF(a.x() + a_dir[0] * stub, a.y() + a_dir[1] * stub)
    b1 = QPointF(b.x() + b_dir[0] * stub, b.y() + b_dir[1] * stub)
    a_horizontal, b_horizontal = bool(a_dir[0]), bool(b_dir[0])
    if a_horizontal != b_horizontal:
        corner = QPointF(b.x(), a.y()) if a_horizontal else QPointF(a.x(), b.y())
        if ahead(a, a_dir, corner) >= 0 and ahead(b, b_dir, corner) >= 0:
            return _simplify([a, corner, b])
        other = QPointF(a1.x(), b1.y()) if a_horizontal else QPointF(b1.x(), a1.y())
        return _simplify([a, a1, other, b1, b])
    if a_horizontal:
        if a_dir == b_dir:
            x = max(a1.x(), b1.x()) if a_dir[0] > 0 else min(a1.x(), b1.x())
        elif ahead(a, a_dir, b) >= 2 * stub:
            x = (a.x() + b.x()) / 2
        else:
            y = (a.y() + b.y()) / 2
            return _simplify([a, a1, QPointF(a1.x(), y), QPointF(b1.x(), y), b1, b])
        return _simplify([a, QPointF(x, a.y()), QPointF(x, b.y()), b])
    if a_dir == b_dir:
        y = max(a1.y(), b1.y()) if a_dir[1] > 0 else min(a1.y(), b1.y())
    elif ahead(a, a_dir, b) >= 2 * stub:
        y = (a.y() + b.y()) / 2
    else:
        x = (a.x() + b.x()) / 2
        return _simplify([a, a1, QPointF(x, a1.y()), QPointF(x, b1.y()), b1, b])
    return _simplify([a, QPointF(a.x(), y), QPointF(b.x(), y), b])


def _simplify(points: list[QPointF]) -> list[QPointF]:
    """Remove pontos repetidos (evita segmentos de tamanho zero nas pontas de seta)."""
    result = [points[0]]
    for point in points[1:]:
        if abs(point.x() - result[-1].x()) > 0.01 or abs(point.y() - result[-1].y()) > 0.01:
            result.append(point)
    return result if len(result) > 1 else [points[0], points[-1]]


def _orthogonalize(points: list[QPointF]) -> list[QPointF]:
    result = [points[0]]
    for point in points[1:]:
        prev = result[-1]
        if abs(prev.x() - point.x()) > 0.5 and abs(prev.y() - point.y()) > 0.5:
            result.append(QPointF(point.x(), prev.y()))
        result.append(point)
    return result


def _rect_path(r: QRectF) -> QPainterPath:
    path = QPainterPath()
    path.addRect(r)
    return path


# =============================================================================== polilinha
def polyline_length(points: list[QPointF]) -> float:
    return sum(QLineF(a, b).length() for a, b in zip(points, points[1:]))


def point_along(points: list[QPointF], fraction: float) -> tuple[QPointF, QPointF]:
    """Ponto a ``fraction`` (0..1) do comprimento e a direção (vetor unitário) do trecho."""
    if len(points) < 2:
        p = points[0] if points else QPointF()
        return p, QPointF(1, 0)
    total = polyline_length(points)
    if total <= 0:
        return points[0], QPointF(1, 0)
    remaining = max(0.0, min(1.0, fraction)) * total
    for a, b in zip(points, points[1:]):
        seg = QLineF(a, b).length()
        if remaining <= seg or b is points[-1]:
            t = 0.0 if seg == 0 else remaining / seg
            direction = QPointF((b.x() - a.x()) / seg, (b.y() - a.y()) / seg) if seg else QPointF(1, 0)
            return QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t), direction
        remaining -= seg
    return points[-1], QPointF(1, 0)


def label_anchor(points: list[QPointF], gx: float, gy: float, offset: QPointF | None) -> QPointF:
    """Posição de um rótulo de aresta (geometria relativa do draw.io: x em -1..1, y perpendicular)."""
    anchor, direction = point_along(points, (gx + 1) / 2)
    normal = QPointF(-direction.y(), direction.x())
    x = anchor.x() + normal.x() * gy
    y = anchor.y() + normal.y() * gy
    if offset is not None:
        x += offset.x()
        y += offset.y()
    return QPointF(x, y)


def polyline_path(points: list[QPointF], rounded: bool = False) -> QPainterPath:
    path = QPainterPath()
    if not points:
        return path
    path.moveTo(points[0])
    if not rounded or len(points) < 3:
        for point in points[1:]:
            path.lineTo(point)
        return path
    radius = 10.0
    for i in range(1, len(points) - 1):
        prev, corner, nxt = points[i - 1], points[i], points[i + 1]
        d1 = QLineF(corner, prev)
        d2 = QLineF(corner, nxt)
        r = min(radius, d1.length() / 2, d2.length() / 2)
        p1 = d1.pointAt(r / d1.length()) if d1.length() else corner
        p2 = d2.pointAt(r / d2.length()) if d2.length() else corner
        path.lineTo(p1)
        path.quadTo(corner, p2)
    path.lineTo(points[-1])
    return path


# =============================================================================== setas
def draw_marker(
    painter: QPainter,
    kind: str | None,
    tip: QPointF,
    before: QPointF,
    size: float,
    filled: bool,
    color: QColor,
    width: float,
) -> QPointF:
    """Desenha a ponta de seta e devolve onde a linha deve terminar."""
    if not kind or kind == "none":
        return tip
    line = QLineF(tip, before)
    if line.length() < 1e-6:
        return tip
    ux, uy = (before.x() - tip.x()) / line.length(), (before.y() - tip.y()) / line.length()
    nx, ny = -uy, ux

    def at(back: float, side: float) -> QPointF:
        return QPointF(tip.x() + ux * back + nx * side, tip.y() + uy * back + ny * side)

    pen = QPen(color, width)
    pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    painter.setPen(pen)
    background = QBrush(QColor("#FFFFFF"))
    solid = QBrush(color)
    length = max(size, 4.0) + width

    if kind in ("block", "blockThin", "classic", "classicThin"):
        half = length * (0.32 if kind.endswith("Thin") else 0.48)
        if kind.startswith("classic"):
            poly = [tip, at(length, half), at(length * 0.7, 0), at(length, -half)]
            base = at(length * 0.7, 0)
        else:
            poly = [tip, at(length, half), at(length, -half)]
            base = at(length, 0)
        painter.setBrush(solid if filled else background)
        painter.drawPolygon(QPolygonF(poly))
        return base
    if kind in ("open", "openThin", "openAsync", "async"):
        half = length * (0.32 if kind == "openThin" else 0.48)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if kind in ("openAsync", "async"):
            painter.drawLine(QLineF(tip, at(length, half)))
        else:
            painter.drawPolyline(QPolygonF([at(length, half), tip, at(length, -half)]))
        return tip
    if kind in ("diamond", "diamondThin"):
        length = max(size, 6.0) + width
        half = length * (0.28 if kind == "diamondThin" else 0.45)
        poly = [tip, at(length / 2, half), at(length, 0), at(length / 2, -half)]
        painter.setBrush(solid if filled else background)
        painter.drawPolygon(QPolygonF(poly))
        return at(length, 0)
    if kind in ("oval", "circle", "circlePlus"):
        radius = max(size, 6.0) / 2
        center = at(radius, 0)
        painter.setBrush(solid if filled and kind != "circlePlus" else background)
        painter.drawEllipse(center, radius, radius)
        if kind == "circlePlus":
            painter.drawLine(QLineF(at(0, 0), at(radius * 2, 0)))
            painter.drawLine(QLineF(at(radius, radius), at(radius, -radius)))
        return at(radius * 2, 0)
    if kind.startswith("ER"):
        return _draw_er_marker(painter, kind, tip, at, max(size, 10.0), background)
    if kind in ("cross", "dash"):
        half = length * 0.45
        if kind == "dash":  # barra inclinada (ex.: fluxo padrão do BPMN)
            painter.drawLine(QLineF(at(length * 0.35, half), at(length * 0.95, -half)))
        else:
            painter.drawLine(QLineF(at(length * 0.5, half), at(length * 0.5, -half)))
            painter.drawLine(QLineF(at(length * 0.2, half), at(length * 0.8, -half)))
        return tip
    # Pontas não suportadas (ERmany, etc.): seta aberta como aproximação.
    half = length * 0.48
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPolyline(QPolygonF([at(length, half), tip, at(length, -half)]))
    return tip


def _draw_er_marker(painter: QPainter, kind: str, tip: QPointF, at: object, size: float, background: QBrush) -> QPointF:
    """Pontas da notação pé de galinha (crow's foot) usadas no DER do draw.io."""
    step = at  # função at(recuo, lateral)
    half = size * 0.5

    def bar(back: float) -> None:
        painter.drawLine(QLineF(step(back, half), step(back, -half)))  # type: ignore[operator]

    def foot() -> None:
        apex = step(size, 0)  # type: ignore[operator]
        painter.drawLine(QLineF(apex, step(0, half)))  # type: ignore[operator]
        painter.drawLine(QLineF(apex, step(0, -half)))  # type: ignore[operator]
        painter.drawLine(QLineF(apex, tip))

    def circle(back: float) -> None:
        radius = size * 0.3
        painter.setBrush(background)
        painter.drawEllipse(step(back + radius, 0), radius, radius)  # type: ignore[operator]

    if kind == "ERone":
        bar(size * 0.6)
    elif kind == "ERmandOne":
        bar(size * 0.45)
        bar(size * 0.8)
    elif kind == "ERmany":
        foot()
    elif kind == "ERoneToMany":
        foot()
        bar(size * 1.3)
    elif kind == "ERzeroToMany":
        foot()
        circle(size * 1.1)
    elif kind == "ERzeroToOne":
        bar(size * 0.5)
        circle(size * 0.85)
    else:
        foot()
    return tip
