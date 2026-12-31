"""Fábricas dos símbolos de circuito (stencils com pinos, blocos, molduras e ligações)."""

from __future__ import annotations

from collections.abc import Sequence

from konektron.domain.catalog import PaletteEntry
from konektron.domain.stencil import Pin, build, points_value

# --------------------------------------------------------------------------- cores (design system Konektron)
BLUE = "fillColor=#CCEBF5;strokeColor=#019BCD;"
ORANGE = "fillColor=#FFE5CD;strokeColor=#FE7D05;"
GREEN = "fillColor=#CCF5E6;strokeColor=#007A4F;"
VIOLET = "fillColor=#EDE9FE;strokeColor=#7C3AED;"
CYAN = "fillColor=#D3F7F7;strokeColor=#0B8F8E;"
GRAY = "fillColor=#F8F9FA;strokeColor=#6C757D;"

BELOW = "html=1;verticalLabelPosition=bottom;verticalAlign=top;align=center;"
INSIDE = "html=1;whiteSpace=wrap;verticalAlign=middle;align=center;"
WIRE = "edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=none;"

SIDES: tuple[Pin, ...] = ((0, 0.5), (1, 0.5))


# =============================================================================== fábricas
def sym(key: str, title: str, category: str, size: tuple[float, float], ops: Sequence[str], pins: Sequence[Pin],
         value: str = "", keywords: str = "", style: str = BELOW, badge: str = "") -> PaletteEntry:
    """Símbolo desenhado em stencil, com pinos."""
    shape = f"shape={build(*size, ops)};points={points_value(pins)};"
    return PaletteEntry(key, title, category, "vertex", shape + style, value, *size, keywords=keywords, badge=badge)


def two(key: str, title: str, category: str, body: Sequence[str], value: str = "", keywords: str = "",
         gap: tuple[int, int] = (20, 40)) -> PaletteEntry:
    """Componente de dois terminais (60×40): os fios chegam até ``gap`` e ``body`` desenha o miolo."""
    leads = [f"s M 0 20 L {gap[0]} 20 M {gap[1]} 20 L 60 20"]
    return sym(key, title, category, (60, 40), [*leads, *body], SIDES, value, keywords)


def block(key: str, title: str, category: str, left: Sequence[str], right: Sequence[str], value: str = "",
           bottom: Sequence[str] = (), top: Sequence[str] = (), width: int = 120, keywords: str = "",
           badge: str = "", color: str = "") -> PaletteEntry:
    """Bloco com pinos nomeados. ``~X`` = ativo em nível baixo (bolinha) e ``>X`` = clock (triângulo)."""
    height = 20 * (max(len(left), len(right), 1) + 1)
    lead = 20
    y0, y1 = (lead if top else 0), (lead if top else 0) + height
    total = y1 + (lead if bottom else 0)
    ops = [f"r {lead} {y0} {width - 2 * lead} {height}"]
    pins: list[Pin] = []

    def side(names: Sequence[str], x_pin: int, x_body: int, sign: int, align: str) -> None:
        first = y0 + (height - 20 * (len(names) - 1)) / 2
        for i, raw in enumerate(names):
            y = first + 20 * i
            inverted, clock = raw.startswith("~"), raw.startswith(">")
            start = x_body
            if inverted:
                ops.append(f"e {x_body - 3 - 3 * sign:g} {y - 3:g} 6 6")
                start = x_body - 6 * sign
            ops.append(f"s M {x_pin} {y:g} L {start} {y:g}")
            text = raw.lstrip("~>")
            offset = 4
            if clock:
                ops.append(f"s M {x_body} {y - 5:g} L {x_body + 8 * sign} {y:g} L {x_body} {y + 5:g}")
                offset = 11
            if text:
                ops.append(f"t {x_body + offset * sign} {y:g} 9 {align} {text}")
            pins.append((x_pin / width, y / total))

    side(left, 0, lead, 1, "left")
    side(right, width, width - lead, -1, "right")
    for names, y_pin, y_body, text_y in ((top, 0, y0, y0 + 8), (bottom, total, y1, y1 - 8)):
        first_x = (width - 20 * (len(names) - 1)) / 2
        for i, name in enumerate(names):
            x = first_x + 20 * i
            ops.append(f"s M {x:g} {y_pin} L {x:g} {y_body}")
            ops.append(f"t {x:g} {text_y} 8 center {name}")
            pins.append((x / width, y_pin / total))
    style = "html=1;verticalAlign=middle;align=center;fontStyle=1;" + color
    return sym(key, title, category, (width, total), ops, pins, value, keywords, style, badge)


def box(key: str, title: str, category: str, value: str, color: str = GRAY, badge: str = "",
         size: tuple[float, float] = (120, 60), keywords: str = "", extra: str = "") -> PaletteEntry:
    """Bloco funcional retangular (arquitetura)."""
    style = f"rounded=0;{INSIDE}fontStyle=1;{color}{extra}"
    return PaletteEntry(key, title, category, "vertex", style, value, *size, keywords=keywords, badge=badge)


def frame(key: str, title: str, category: str, value: str, size: tuple[float, float], color: str,
           badge: str = "", keywords: str = "", dashed: bool = False) -> PaletteEntry:
    """Moldura: agrupa outros blocos (título no topo)."""
    style = ("rounded=0;html=1;whiteSpace=wrap;verticalAlign=top;align=left;spacingLeft=8;spacingTop=4;"
             f"fontStyle=1;{color}" + ("dashed=1;" if dashed else ""))
    return PaletteEntry(key, title, category, "vertex", style, value, *size, keywords=keywords, badge=badge)


def wire(key: str, title: str, category: str, style: str = "", value: str = "", keywords: str = "") -> PaletteEntry:
    return PaletteEntry(key, title, category, "edge", WIRE + style, value, keywords=keywords)
