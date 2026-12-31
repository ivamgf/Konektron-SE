"""Stencils embutidos do draw.io (``shape=stencil(...)``) e pinos de conexão.

O draw.io aceita uma forma vetorial própria dentro do estilo da célula: um XML ``<shape>``
codificado em URL, compactado (deflate) e em base64. Os símbolos de circuito usam esse recurso,
então abrem no draw.io com o mesmo desenho, sem depender de bibliotecas externas.
"""

from __future__ import annotations

import base64
import binascii
import json
import urllib.parse
import zlib
from collections.abc import Iterable, Sequence
from functools import lru_cache
from xml.sax.saxutils import quoteattr

from konektron.domain.exceptions import InvalidDiagramError
from konektron.domain.style import Style

Pin = tuple[float, float]
PINS_FLAG = "knkPins"  # formas comuns (retângulo, texto) que também têm pinos
DIRECTIONS = ("east", "south", "west", "north")  # ordem horária, como no draw.io
MAX_STENCIL_BYTES = 2_000_000
_PREFIX = "stencil("
_ARITY = {"M": 2, "L": 2, "Q": 4, "C": 6, "Z": 0}
_COORDS = {
    "Q": ("x1", "y1", "x2", "y2"),
    "C": ("x1", "y1", "x2", "y2", "x3", "y3"),
}


# =============================================================================== codificação
def encode(xml: str) -> str:
    compressor = zlib.compressobj(9, zlib.DEFLATED, -15)
    data = compressor.compress(urllib.parse.quote(xml, safe="~()*!.'-_").encode("ascii")) + compressor.flush()
    return f"{_PREFIX}{base64.b64encode(data).decode('ascii')})"


def is_stencil(shape: str | None) -> bool:
    return bool(shape) and str(shape).startswith(_PREFIX) and str(shape).endswith(")")


def decode(shape: str) -> str:
    """XML do stencil. Limita o tamanho: o arquivo pode vir de terceiros."""
    try:
        data = base64.b64decode(shape[len(_PREFIX):-1])
        inflater = zlib.decompressobj(-15)
        raw = inflater.decompress(data, MAX_STENCIL_BYTES)
        if inflater.unconsumed_tail:
            raise InvalidDiagramError("Stencil grande demais.")
        return urllib.parse.unquote(raw.decode("utf-8"))
    except (ValueError, binascii.Error, zlib.error) as exc:
        raise InvalidDiagramError("Stencil inválido.") from exc


# =============================================================================== escrita
def _path(text: str) -> str:
    """Caminho no estilo SVG (só M, L, Q, C e Z, coordenadas absolutas) → XML do stencil."""
    out: list[str] = []
    tokens = text.replace(",", " ").split()
    i = 0
    while i < len(tokens):
        command, i = tokens[i], i + 1
        values = tokens[i:i + _ARITY[command]]
        i += _ARITY[command]
        if command == "Z":
            out.append("<close/>")
        elif command in "ML":
            out.append(f'<{"move" if command == "M" else "line"} x="{values[0]}" y="{values[1]}"/>')
        else:
            attrs = " ".join(f'{k}="{v}"' for k, v in zip(_COORDS[command], values, strict=True))
            out.append(f'<{"quad" if command == "Q" else "curve"} {attrs}/>')
    return f"<path>{''.join(out)}</path>"


def _op(op: str) -> str:
    """Um comando de desenho:

    ``s``/``f`` caminho só com traço / preenchido; ``r x y w h`` retângulo; ``e x y w h`` elipse;
    ``l x y w h`` elipse só com traço; ``d x y raio`` ponto cheio; ``k x1 y1 x2 y2 x3 y3`` seta cheia;
    ``w n`` espessura; ``dash``/``solid``; ``fill``/``stroke``/``ink`` cor
    fixa de preenchimento/traço/texto; ``t x y tamanho alinhamento texto``.
    """
    name, _, rest = op.strip().partition(" ")
    if name == "s":
        return _path(rest) + "<stroke/>"
    if name == "f":
        return _path(rest) + "<fillstroke/>"
    if name in ("r", "e", "l"):
        x, y, w, h = rest.split()
        tag = "rect" if name == "r" else "ellipse"
        return f'<{tag} x="{x}" y="{y}" w="{w}" h="{h}"/>' + ("<stroke/>" if name == "l" else "<fillstroke/>")
    if name == "d":  # ponto na cor do traço: linha mínima com ponta redonda
        x, y, radius = rest.split()
        return (f'<save/><linecap cap="round"/><strokewidth width="{float(radius) * 2:g}"/>'
                + _path(f"M {x} {y} L {float(x) + 0.01:g} {y}") + "<stroke/><restore/>")
    if name == "k":  # triângulo na cor do traço: contornos grossos, um dentro do outro
        v = [float(n) for n in rest.split()]
        cx, cy = sum(v[::2]) / 3, sum(v[1::2]) / 3
        path = ""
        for k in (1, 0.6, 0.25):
            corners = [f"{cx + (v[i] - cx) * k:.4g} {cy + (v[i + 1] - cy) * k:.4g}" for i in (0, 2, 4)]
            path += f"M {corners[0]} L {corners[1]} L {corners[2]} Z "
        return f'<save/><linejoin join="round"/><strokewidth width="2"/>{_path(path)}<stroke/><restore/>'
    if name == "w":
        return f'<strokewidth width="{rest}"/>'
    if name in ("fill", "stroke", "ink"):  # cores fixas (camadas de layout, die shot)
        return f'<{ {"fill": "fillcolor", "stroke": "strokecolor", "ink": "fontcolor"}[name]} color="{rest}"/>'
    if name in ("dash", "solid"):
        return f'<dashed dashed="{int(name == "dash")}"/>'
    if name == "t":
        x, y, size, align, text = rest.split(" ", 4)
        return (f'<fontsize size="{size}"/><text str={quoteattr(text)} x="{x}" y="{y}" align="{align}" '
                'valign="middle"/>')
    raise ValueError(f"Comando de stencil desconhecido: {op!r}")


def build(width: float, height: float, ops: Iterable[str]) -> str:
    """Monta o valor de ``shape`` a partir de comandos de desenho."""
    body = "".join(_op(op) for op in ops)
    return encode(f'<shape w="{width:g}" h="{height:g}" aspect="variable" strokewidth="inherit">'
                  f"<foreground>{body}</foreground></shape>")


# =============================================================================== pinos
def points_value(pins: Sequence[Pin]) -> str:
    return "[" + ",".join(f"[{x:.4g},{y:.4g},0]" for x, y in pins) + "]"


@lru_cache(maxsize=512)
def _parse_points(raw: str) -> tuple[Pin, ...]:
    try:
        return tuple((float(p[0]), float(p[1])) for p in json.loads(raw))
    except (ValueError, TypeError, IndexError, KeyError):
        return ()


def pins_of(style: Style) -> tuple[Pin, ...]:
    """Pinos relativos (0–1) da forma; vazio quando ela não tem pontos fixos."""
    if not (is_stencil(style.get("shape")) or style.flag(PINS_FLAG)):
        return ()
    return _parse_points(style.get("points") or "")


def oriented(x: float, y: float, style: Style) -> Pin:
    """Aplica ``direction`` (giro de 90°) e o espelhamento a um ponto relativo da forma."""
    direction = style.get("direction")
    if direction == "south":
        x, y = 1 - y, x
    elif direction == "west":
        x, y = 1 - x, 1 - y
    elif direction == "north":
        x, y = y, 1 - x
    if style.flag("flipH"):
        x = 1 - x
    if style.flag("flipV"):
        y = 1 - y
    return x, y


def next_direction(style: Style) -> str | None:
    """Próximo giro horário (``None`` = posição original, sem a chave no estilo)."""
    current = style.get("direction") or "east"
    index = DIRECTIONS.index(current) if current in DIRECTIONS else 0
    following = DIRECTIONS[(index + 1) % 4]
    return None if following == "east" else following


def rotated(style: Style) -> Style:
    """Estilo do símbolo girado 90°: de pé, o texto de baixo vai para o lado (senão ficaria sobre o fio)."""
    direction = next_direction(style)
    style = style.with_value("direction", direction)
    upright = direction in ("south", "north")
    if upright and style.get("verticalLabelPosition") == "bottom":
        return style.with_values({"verticalLabelPosition": None, "labelPosition": "right", "align": "left",
                                  "verticalAlign": "middle", "spacingLeft": "4"})
    if not upright and style.get("labelPosition") == "right":
        return style.with_values({"verticalLabelPosition": "bottom", "labelPosition": None, "align": "center",
                                  "verticalAlign": "top", "spacingLeft": None})
    return style
