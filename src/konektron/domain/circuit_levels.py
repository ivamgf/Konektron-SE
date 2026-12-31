"""Pacotes por nível de projeto: layout, interior do CI, porta CMOS, microarquitetura e die shot.

(Esquemático, blocos e SoC usam os pacotes de ``circuit_catalog.py``.)
"""

from __future__ import annotations

from collections.abc import Sequence
from random import Random

from konektron.domain.catalog import ChildSpec, PaletteCategory, PaletteEntry
from konektron.domain.circuit_shapes import (
    BELOW,
    BLUE,
    CYAN,
    GRAY,
    GREEN,
    INSIDE,
    ORANGE,
    SIDES,
    VIOLET,
    box,
    frame,
    sym,
)
from konektron.domain.stencil import Pin

LM, LP, INT, CM, UA, DS = "lay_mask", "lay_pcb", "ci_interior", "cmos_porta", "uarch", "die_shot"
_CORNERS: tuple[Pin, ...] = ((0, .5), (1, .5), (.5, 0), (.5, 1))

# =============================================================================== layout: máscaras do CI
# (preenchimento, contorno) — cores usuais dos editores de layout
LAYERS: dict[str, tuple[str, str]] = {
    "nwell": ("#FFF3CD", "#B58900"), "pwell": ("#E2E3E5", "#6C757D"), "ndiff": ("#4DDBA8", "#007A4F"),
    "pdiff": ("#F2B880", "#A65200"), "poly": ("#E35D6A", "#9C1C28"), "contact": ("#212529", "#212529"),
    "metal1": ("#6EA8FE", "#0A58CA"), "metal2": ("#C4B5FD", "#6D28D9"), "metal3": ("#7FE7E6", "#0B8F8E"),
    "via": ("#FFFFFF", "#212529"),
}
Rect = tuple[str, float, float, float, float]


def _layers(rects: Sequence[Rect], contacts: Sequence[tuple[float, float]] = (),
            texts: Sequence[str] = ()) -> list[str]:
    """Empilha retângulos de camadas, contatos (centros) e textos."""
    ops: list[str] = []
    for layer, x, y, w, h in rects:
        fill, stroke = LAYERS[layer]
        ops += [f"fill {fill}", f"stroke {stroke}", f"r {x} {y} {w} {h}"]
    ops += ["fill #212529", "stroke #212529", *(f"r {x - 3} {y - 3} 6 6" for x, y in contacts), "ink #212529", *texts]
    return ops


def _layer(key: str, title: str, name: str, size: tuple[int, int], keywords: str) -> PaletteEntry:
    fill, stroke = LAYERS[name]
    style = (f"rounded=0;{INSIDE}fillColor={fill};strokeColor={stroke};fillOpacity=70;fontColor=#212529;"
             + ("dashed=1;" if name.endswith("well") else ""))
    return PaletteEntry(key, title, LM, "vertex", style, "", *size, keywords=f"camada mascara {keywords}")


def _spiral(turns: int, size: float, pitch: float) -> str:
    """Espiral quadrada (indutor integrado), de fora para dentro."""
    low, high = pitch, size - pitch
    points = [(0.0, high), (high, high)]
    for i in range(turns):
        a, b = low + i * pitch, high - i * pitch
        points += [(b, a), (a, a), (a, b - pitch), (b - pitch, b - pitch)]
    return "s " + " ".join(f"{'M' if i == 0 else 'L'} {x:g} {y:g}" for i, (x, y) in enumerate(points))


_RAILS: tuple[Rect, ...] = (("metal1", 0, 0, 1, 20), ("metal1", 0, 180, 1, 20))


def _cell(width: int, rects: Sequence[Rect], contacts: Sequence[tuple[float, float]],
          texts: Sequence[str]) -> list[str]:
    """Célula-padrão: poço N em cima, trilhos VDD/VSS e as camadas dadas."""
    rails: list[Rect] = [(layer, x, y, width, h) for layer, x, y, _w, h in _RAILS]
    return _layers([("nwell", 0, 0, width, 100), *rects[:2], *rails, *rects[2:]], contacts,
                   ["t 6 10 9 left VDD", "t 6 190 9 left VSS", *texts])


_RAIL_PINS: tuple[Pin, ...] = ((0, .05), (1, .05), (0, .95), (1, .95), (0, .525), (1, .525))

LAYOUT_MASK: tuple[PaletteEntry, ...] = (
    _layer("lay.nwell", "Poço N (N-well)", "nwell", (160, 80), "nwell poco"),
    _layer("lay.pwell", "Poço P (P-well)", "pwell", (160, 80), "pwell poco"),
    _layer("lay.ndiff", "Difusão N+", "ndiff", (80, 40), "difusao n active"),
    _layer("lay.pdiff", "Difusão P+", "pdiff", (80, 40), "difusao p active"),
    _layer("lay.poly", "Polissilício", "poly", (10, 100), "poly gate porta"),
    _layer("lay.metal1", "Metal 1", "metal1", (120, 20), "metal1"),
    _layer("lay.metal2", "Metal 2", "metal2", (20, 120), "metal2"),
    _layer("lay.metal3", "Metal 3", "metal3", (120, 20), "metal3"),
    _layer("lay.contact", "Contato", "contact", (10, 10), "contato contact"),
    _layer("lay.via", "Via", "via", (10, 10), "via metal"),
    sym("lay.contacts", "Matriz de contatos", LM, (50, 50),
        _layers([("metal1", 0, 0, 50, 50)], [(x, y) for x in (10, 25, 40) for y in (10, 25, 40)]), _CORNERS, "",
        "matriz contatos vias array"),
    sym("lay.nmos", "Transistor NMOS (layout)", LM, (80, 80), _layers(
        [("ndiff", 5, 20, 70, 40), ("poly", 36, 5, 8, 70), ("metal1", 12, 24, 14, 32), ("metal1", 54, 24, 14, 32)],
        [(19, 32), (19, 48), (61, 32), (61, 48)]), [(0, .5), (1, .5), (.5, 0), (.5, 1)], "NMOS",
        "nmos transistor layout"),
    sym("lay.pmos", "Transistor PMOS (layout)", LM, (80, 80), _layers(
        [("nwell", 0, 0, 80, 80), ("pdiff", 8, 20, 64, 40), ("poly", 36, 8, 8, 64), ("metal1", 13, 24, 14, 32),
         ("metal1", 53, 24, 14, 32)], [(20, 32), (20, 48), (60, 32), (60, 48)]), _CORNERS, "PMOS",
        "pmos transistor layout"),
    sym("lay.finger", "Transistor multi-dedos", LM, (160, 100), _layers(
        [("ndiff", 5, 25, 150, 50), ("poly", 28, 5, 104, 8), *(("poly", 28 + 32 * i, 5, 8, 80) for i in range(4)),
         *(("metal1", 10 + 32 * i, 29, 12, 42) for i in range(5))],
        [(16 + 32 * i, y) for i in range(5) for y in (38, 50, 62)]), _CORNERS, "W/L × 4", "fingers multidedos"),
    sym("lay.inv", "Célula inversor", LM, (100, 200), _cell(100, [
        ("pdiff", 20, 40, 60, 40), ("ndiff", 20, 130, 60, 30), ("poly", 46, 30, 8, 140), ("poly", 16, 100, 34, 10),
        ("metal1", 25, 10, 12, 64), ("metal1", 25, 134, 12, 56), ("metal1", 63, 45, 12, 110),
        ("metal1", 63, 98, 37, 14), ("metal1", 0, 98, 26, 14)],
        [(31, 52), (31, 68), (69, 52), (69, 68), (31, 145), (69, 145), (20, 105)],
        ["t 5 105 10 center A", "t 90 105 10 center Y"]), _RAIL_PINS, "INV", "celula inversor standard cell"),
    sym("lay.nand2", "Célula NAND2", LM, (140, 200), _cell(140, [
        ("pdiff", 20, 40, 100, 40), ("ndiff", 20, 130, 100, 30), ("poly", 46, 30, 8, 140), ("poly", 86, 30, 8, 140),
        ("metal1", 25, 10, 12, 64), ("metal1", 103, 10, 12, 64), ("metal1", 64, 45, 12, 66),
        ("metal1", 25, 134, 12, 56), ("metal1", 64, 98, 76, 14), ("metal1", 103, 98, 12, 58)],
        [(31, 52), (31, 68), (109, 52), (109, 68), (70, 52), (70, 68), (31, 145), (109, 145)],
        ["ink #FFFFFF", "t 50 120 9 center A", "t 90 120 9 center B", "ink #212529", "t 130 105 10 center Y"]),
        _RAIL_PINS, "NAND2", "celula nand standard cell"),
    sym("lay.nor2", "Célula NOR2", LM, (140, 200), _cell(140, [
        ("pdiff", 20, 40, 100, 40), ("ndiff", 20, 130, 100, 30), ("poly", 46, 30, 8, 140), ("poly", 86, 30, 8, 140),
        ("metal1", 25, 10, 12, 64), ("metal1", 103, 45, 12, 66), ("metal1", 64, 98, 12, 58),
        ("metal1", 25, 134, 12, 56), ("metal1", 103, 134, 12, 56), ("metal1", 64, 98, 76, 14)],
        [(31, 52), (31, 68), (109, 52), (109, 68), (70, 145), (31, 145), (109, 145)],
        ["ink #FFFFFF", "t 50 90 9 center A", "t 90 90 9 center B", "ink #212529", "t 130 105 10 center Y"]),
        _RAIL_PINS, "NOR2", "celula nor standard cell"),
    sym("lay.guard", "Anel de guarda", LM, (160, 120),
        ["fill none", "stroke #007A4F", "w 10", "r 6 6 148 108", "w 1", "fill #212529", "stroke #212529",
         *(f"r {x} {y} 4 4" for x in range(14, 146, 14) for y in (4, 112)),
         *(f"r {x} {y} 4 4" for x in (4, 152) for y in range(18, 104, 14))], _CORNERS, "", "guard ring anel guarda"),
    sym("lay.resistor", "Resistor de polissilício", LM, (120, 80),
        ["stroke #C9414F", "w 8", "s M 10 70 L 10 10 L 35 10 L 35 70 L 60 70 L 60 10 L 85 10 L 85 70 L 110 70 L 110 10",
         "w 1", "fill #212529", "stroke #212529", "r 7 64 6 6", "r 107 10 6 6"], [(1 / 12, 1), (11 / 12, 0)], "R",
        "resistor poly serpentina"),
    sym("lay.mim", "Capacitor MIM", LM, (80, 80), _layers(
        [("metal2", 0, 0, 80, 80), ("metal3", 10, 10, 60, 60)],
        [(x, y) for x in (22, 40, 58) for y in (22, 40, 58)]), _CORNERS, "C", "capacitor mim"),
    sym("lay.inductor", "Indutor integrado (espiral)", LM, (120, 120),
        ["stroke #6D28D9", "w 7", _spiral(3, 120, 13)], [(0, 107 / 120)], "L", "indutor espiral rf"),
    sym("lay.pad", "Pad de solda (bond pad)", LM, (60, 60), _layers(
        [("metal3", 0, 0, 60, 60), ("metal2", 6, 6, 48, 48), ("via", 14, 14, 32, 32)]), _CORNERS, "", "pad bond"),
    sym("lay.dimension", "Cota (medida)", LM, (120, 20),
        ["stroke #495057", "ink #495057", "s M 0 0 L 0 20 M 120 0 L 120 20 M 4 10 L 116 10", "k 1 10 8 7 8 13",
         "k 119 10 112 7 112 13"], (), "2λ", "cota medida drc regra", "html=1;align=center;verticalAlign=bottom;"
        "labelBackgroundColor=none;spacingBottom=10;"),
)

# =============================================================================== layout: PCB
_PAD, _SILK, _HOLE = "fill #F5C26B", "stroke #B87333", "fill #FFFFFF"


def _smd(pads: Sequence[tuple[float, float, float, float]], outline: Sequence[str]) -> list[str]:
    return ["stroke #495057", "fill none", *outline, _PAD, _SILK, *(f"r {x} {y} {w} {h}" for x, y, w, h in pads)]


def _tht(centers: Sequence[tuple[float, float]], outline: Sequence[str], square_first: bool = True) -> list[str]:
    ops = ["stroke #495057", "fill none", *outline, _SILK]
    for i, (x, y) in enumerate(centers):
        shape = "r" if square_first and i == 0 else "e"
        ops += [_PAD, f"{shape} {x - 7} {y - 7} 14 14", _HOLE, f"e {x - 3.5} {y - 3.5} 7 7"]
    return ops


def _centers(points: Sequence[tuple[float, float]], w: float, h: float) -> list[Pin]:
    return [(x / w, y / h) for x, y in points]


_SOIC = [(x, y) for x, ys in ((8, (20, 40, 60, 80)), (92, (80, 60, 40, 20))) for y in ys]
_QFP = ([(8, 30 + 14 * i) for i in range(8)] + [(30 + 14 * i, 150) for i in range(8)]
        + [(150, 128 - 14 * i) for i in range(8)] + [(128 - 14 * i, 8) for i in range(8)])
_DIP = [(x, y) for x, ys in ((20, (20, 40, 60, 80)), (80, (80, 60, 40, 20))) for y in ys]
_SOT = [(10, 15), (10, 45), (50, 30)]


def _trace(key: str, title: str, color: str, width: int, keywords: str) -> PaletteEntry:
    return PaletteEntry(key, title, LP, "edge",
                        f"edgeStyle=none;rounded=1;html=1;endArrow=none;strokeWidth={width};strokeColor={color};",
                        keywords=f"pcb trilha {keywords}")


LAYOUT_PCB: tuple[PaletteEntry, ...] = (
    frame("pcb.board", "Contorno da placa", LP, "PCB", (520, 360),
          "fillColor=#E6FAF3;strokeColor=#007A4F;strokeWidth=2;fontColor=#007A4F;", "PCB", "pcb placa contorno"),
    PaletteEntry("pcb.pour", "Plano de cobre (GND)", LP, "vertex",
                 f"rounded=0;{INSIDE}fillColor=#4DDBA8;strokeColor=#007A4F;fillOpacity=40;verticalAlign=bottom;", "GND",
                 200, 120, keywords="pcb plano terra cobre pour"),
    PaletteEntry("pcb.keepout", "Área proibida (keep-out)", LP, "vertex",
                 f"rounded=0;{INSIDE}fillColor=none;strokeColor=#DC3545;dashed=1;fontColor=#DC3545;", "Keep-out", 120,
                 80, keywords="pcb keepout proibida"),
    _trace("pcb.top", "Trilha – camada superior", "#DC3545", 3, "top superior"),
    _trace("pcb.bottom", "Trilha – camada inferior", "#0D6EFD", 3, "bottom inferior"),
    _trace("pcb.power", "Trilha de potência", "#DC3545", 8, "potencia larga"),
    _trace("pcb.ratsnest", "Ligação não roteada", "#6C757D", 1, "ratsnest airwire"),
    sym("pcb.via", "Via", LP, (20, 20), [_PAD, _SILK, "e 2 2 16 16", _HOLE, "e 6 6 8 8"], [(.5, .5)], "",
        "pcb via furo metalizado"),
    sym("pcb.tht", "Pad THT", LP, (20, 20), _tht([(10, 10)], (), False), [(.5, .5)], "", "pcb pad tht furo"),
    sym("pcb.smd", "Pad SMD", LP, (30, 20), _smd([(0, 0, 30, 20)], ()), [(.5, .5)], "", "pcb pad smd"),
    sym("pcb.0805", "Footprint 0805 (R/C)", LP, (60, 30), _smd([(0, 3, 18, 24), (42, 3, 18, 24)],
        ["s M 20 2 L 40 2 M 20 28 L 40 28"]), [(.15, .5), (.85, .5)], "R1", "pcb 0805 0603 smd resistor capacitor"),
    sym("pcb.axial", "Footprint resistor THT", LP, (120, 30), _tht([(10, 15), (110, 15)],
        ["r 30 5 60 20", "s M 18 15 L 30 15 M 90 15 L 102 15"], False), _centers([(10, 15), (110, 15)], 120, 30), "R1",
        "pcb resistor axial tht"),
    sym("pcb.ecap", "Footprint capacitor eletrolítico", LP, (60, 60), _tht([(18, 30), (42, 30)],
        ["l 1 1 58 58", "s M 6 12 L 14 12 M 10 8 L 10 16"]), _centers([(18, 30), (42, 30)], 60, 60), "C1",
        "pcb capacitor eletrolitico"),
    sym("pcb.sot23", "Footprint SOT-23", LP, (60, 60), _smd([(x - 9, y - 6, 18, 12) for x, y in _SOT],
        ["r 21 5 18 50"]), _centers(_SOT, 60, 60), "Q1", "pcb sot23 transistor"),
    sym("pcb.soic8", "Footprint SOIC-8", LP, (100, 100), _smd([(x - 8, y - 5, 16, 10) for x, y in _SOIC],
        ["r 20 8 60 84", "l 26 14 8 8"]), _centers(_SOIC, 100, 100), "U1", "pcb soic so8 smd"),
    sym("pcb.dip8", "Footprint DIP-8", LP, (100, 100), _tht(_DIP, ["r 32 5 36 90", "s M 44 5 C 44 13 56 13 56 5"]),
        _centers(_DIP, 100, 100), "U1", "pcb dip tht"),
    sym("pcb.qfp32", "Footprint QFP-32", LP, (158, 158), _smd(
        [(x - 8, y - 4, 16, 8) if x in (8, 150) else (x - 4, y - 8, 8, 16) for x, y in _QFP],
        ["r 22 22 114 114", "l 28 28 8 8"]), _centers(_QFP, 158, 158), "U1", "pcb qfp tqfp microcontrolador"),
    sym("pcb.header", "Barra de pinos 1×6", LP, (120, 20), _tht([(10 + 20 * i, 10) for i in range(6)],
        ["r 0 0 120 20"]), _centers([(10 + 20 * i, 10) for i in range(6)], 120, 20), "J1", "pcb header conector pinos"),
    sym("pcb.usb", "Conector USB-C", LP, (90, 70), _smd([(17 + 10 * i, 0, 6, 16) for i in range(6)]
        + [(0, 20, 10, 18), (80, 20, 10, 18)], ["r 6 10 78 60"]),
        _centers([(20 + 10 * i, 8) for i in range(6)], 90, 70),
        "J2", "pcb usb conector"),
    sym("pcb.hole", "Furo de fixação", LP, (40, 40), [_PAD, _SILK, "e 0 0 40 40", _HOLE, "e 9 9 22 22"], (), "",
        "pcb furo parafuso m3"),
    sym("pcb.fiducial", "Fiducial", LP, (30, 30), ["stroke #6C757D", "l 1 1 28 28", _PAD, _SILK, "e 9 9 12 12"], (),
        "", "pcb fiducial"),
)

# =============================================================================== interior de um CI
_GOLD = "stroke #C98A00"


def _opened_dip() -> list[str]:
    """CI aberto visto de cima: leadframe, die e fios de ouro."""
    ops = ["fill #4F4F4F", "stroke #212529", "r 0 25 320 130", "fill #C0C0C0", "stroke #808080"]
    wires = []
    for i in range(7):
        x = 40 + 40 * i
        inner = 160 + (x - 160) * 0.62
        pad = 160 + (x - 160) * 0.30
        for out, edge, y_in, y_pad in ((0, 25, 52, 70), (180, 155, 128, 110)):
            ops.append(f"f M {x - 7} {out} L {x + 7} {out} L {x + 7} {edge} L {inner + 6:g} {y_in} L {inner - 6:g} "
                       f"{y_in} L {x - 7} {edge} Z")
            wires.append(f"M {inner:g} {y_in} Q {(inner + pad) / 2:g} {(y_in + y_pad) / 2:g} {pad:g} {y_pad}")
    ops += ["r 100 60 120 60", "fill #6D28D9", "stroke #4C1D95", "r 112 66 96 48", "fill #C4B5FD",
            "r 120 78 24 24", "r 150 78 50 10", "r 150 92 22 10", "r 178 92 22 10", _GOLD, "w 2",
            "s " + " ".join(wires)]
    return ops


_DIP_PINS = [((40 + 40 * i) / 320, y) for y in (1, 0) for i in range(7)]


def _silicon(width: int, y: int, h: int) -> list[str]:
    return ["fill #DCDCDC", "stroke #6C757D", f"r 0 {y} {width} {h}"]


def _mos_cut(x: float, y: float, diff: str) -> list[str]:
    """Corte de um MOSFET planar com a superfície em ``y``."""
    fill, stroke = LAYERS[diff]
    pf, ps = LAYERS["poly"]
    return [f"fill {fill}", f"stroke {stroke}",
            f"f M {x} {y} L {x + 36} {y} L {x + 36} {y + 12} Q {x + 36} {y + 22} {x + 26} {y + 22} L {x + 10} {y + 22} "
            f"Q {x} {y + 22} {x} {y + 12} Z",
            f"f M {x + 64} {y} L {x + 100} {y} L {x + 100} {y + 12} Q {x + 100} {y + 22} {x + 90} {y + 22} "
            f"L {x + 74} {y + 22} Q {x + 64} {y + 22} {x + 64} {y + 12} Z",
            "fill #FFF3CD", "stroke #B58900", f"r {x + 32} {y - 5} 36 5", f"fill {pf}", f"stroke {ps}",
            f"r {x + 32} {y - 25} 36 20", "fill #808080", "stroke #4F4F4F", f"r {x + 12} {y - 40} 10 40",
            f"r {x + 78} {y - 40} 10 40"]


_STACK = ["fill #EEF6FF", "stroke #ADB5BD", "r 0 0 240 200"]
for _i, (_name, _y, _h) in enumerate((("M4", 10, 26), ("M3", 56, 18), ("M2", 92, 14), ("M1", 124, 10))):
    _pitch = 60 - 12 * _i
    _STACK += [f"fill {LAYERS[('metal3', 'metal2', 'metal1', 'metal1')[_i]][0]}", "stroke #495057",
               *(f"r {x} {_y} {_pitch - 14} {_h}" for x in range(34, 240 - _pitch + 14, _pitch)),
               "fill #808080", *(f"r {x + (_pitch - 14) / 2 - 3:g} {_y + _h} 6 {(20, 18, 18, 22)[_i]}"
                                 for x in range(34, 240 - _pitch + 14, _pitch * 2)), "ink #212529",
               f"t 16 {_y + _h / 2:g} 9 center {_name}"]
_STACK += ["fill #DCDCDC", "stroke #6C757D", "r 0 156 240 44", "t 120 184 10 center FEOL (transistores)"]

INTERIOR: tuple[PaletteEntry, ...] = (
    sym("int.opened", "CI aberto (vista superior)", INT, (320, 180), _opened_dip(), _DIP_PINS, "",
        "ci aberto decap leadframe die fios"),
    sym("int.wirebond", "Corte: wire bond", INT, (360, 140),
        ["fill #4F4F4F", "stroke #212529", "f M 40 10 L 320 10 L 330 90 L 30 90 Z", "fill #C0C0C0", "stroke #808080",
         "f M 0 110 L 20 110 L 20 60 L 90 60 L 90 68 L 28 68 L 28 118 L 0 118 Z",
         "f M 360 110 L 340 110 L 340 60 L 270 60 L 270 68 L 332 68 L 332 118 L 360 118 Z", "r 110 70 140 10",
         "fill #FFC107", "r 125 65 110 5", "fill #6D28D9", "stroke #4C1D95", "r 125 48 110 17", _GOLD, "w 2",
         "s M 135 48 C 130 22 90 22 80 60 M 225 48 C 230 22 270 22 280 60", "w 1", "ink #FFFFFF",
         "t 180 57 10 center Die", "t 180 28 10 center Resina (molding)", "ink #212529", "t 180 104 10 center Die pad",
         "t 60 128 10 center Terminal"], [(0, .8), (1, .8)], "", "corte wire bond encapsulamento"),
    sym("int.flipchip", "Corte: flip-chip BGA", INT, (360, 160),
        ["fill #C0C0C0", "stroke #808080", "f M 40 10 L 320 10 L 320 90 L 300 90 L 300 30 L 60 30 L 60 90 L 40 90 Z",
         "fill #FFC107", "stroke #B58900", "r 100 30 160 6", "fill #6D28D9", "stroke #4C1D95", "r 100 36 160 30",
         "fill #A9A9A9", "stroke #696969", *(f"e {106 + 15 * i} 67 10 10" for i in range(10)), "fill #4DDBA8",
         "stroke #007A4F", "r 10 78 340 34", "s M 30 90 L 330 90 M 30 100 L 330 100", "fill #C0C0C0", "stroke #808080",
         *(f"e {20 + 34 * i} 113 18 18" for i in range(10)), "ink #FFFFFF", "t 180 51 11 center Die (face para baixo)",
         "ink #212529", "t 180 20 10 center Dissipador (IHS)", "t 180 146 10 center Esferas de solda"], _CORNERS, "",
        "corte flip chip bga c4"),
    sym("int.stack3d", "Corte: empilhamento 3D (TSV)", INT, (260, 150),
        [*(op for i in range(4) for op in ("fill " + ("#C4B5FD", "#A78BFA", "#8B5CF6", "#6D28D9")[i],
                                           "stroke #4C1D95", f"r 20 {10 + 28 * i} 220 20")), "fill #F5C26B",
         "stroke #B87333", *(f"r {40 + 30 * i} 10 6 108" for i in range(7)), "fill #DDD6FE", "stroke #5B21B6",
         "r 0 118 260 24", "t 130 130 10 center Interposer"], _CORNERS, "", "3d tsv empilhamento hbm chiplet"),
    sym("int.mosfet", "Corte: MOSFET planar", INT, (160, 110), [*_silicon(160, 45, 65), *_mos_cut(30, 45, "ndiff"),
        "ink #212529", "t 48 56 9 center n+", "t 112 56 9 center n+", "t 80 92 10 center Substrato p",
        "ink #FFFFFF", "t 80 30 9 center G"], [(.29, .04), (.7, .04), (.5, .18), (.5, 1)], "",
        "corte mosfet planar transistor"),
    sym("int.cmos", "Corte: par CMOS", INT, (320, 130), [*_silicon(320, 45, 85), "fill #FFF3CD", "stroke #B58900",
        "f M 165 45 L 315 45 L 315 80 Q 315 95 300 95 L 180 95 Q 165 95 165 80 Z", *_mos_cut(30, 45, "ndiff"),
        *_mos_cut(190, 45, "pdiff"), "fill #FFFFFF", "stroke #6C757D", "r 146 45 26 20", "ink #212529",
        "t 159 55 8 center STI", "t 48 56 9 center n+", "t 112 56 9 center n+", "t 208 56 9 center p+",
        "t 272 56 9 center p+", "t 240 84 10 center Poço n", "t 80 112 10 center Substrato p", "ink #FFFFFF",
        "t 80 30 9 center G", "t 240 30 9 center G"], [(.144, .04), (.35, .04), (.644, .04), (.85, .04)], "",
        "corte cmos nmos pmos poco sti"),
    sym("int.finfet", "Corte: FinFET", INT, (160, 120), [*_silicon(160, 80, 40), "fill #FFFFFF", "stroke #6C757D",
        "r 0 62 160 18", "fill #E35D6A", "stroke #9C1C28", "r 15 14 130 48", "fill #DCDCDC", "stroke #6C757D",
        *(f"f M {30 + 40 * i} 80 L {33 + 40 * i} 28 L {43 + 40 * i} 28 L {46 + 40 * i} 80 Z" for i in range(3)),
        "ink #212529", "t 80 100 10 center Substrato", "t 12 71 8 center STI", "ink #FFFFFF",
        "t 80 21 9 center Porta"], _CORNERS, "", "finfet aleta transistor 3d"),
    sym("int.gaa", "Corte: GAA (nanofolhas)", INT, (120, 120), [*_silicon(120, 95, 25), "fill #E35D6A",
        "stroke #9C1C28", "r 15 8 90 87", "fill #DCDCDC", "stroke #B58900", *(f"r 32 {18 + 25 * i} 56 12"
        for i in range(3))], _CORNERS, "", "gaa nanosheet nanofolha transistor"),
    sym("int.beol", "Corte: camadas de metal (BEOL)", INT, (240, 200), _STACK, _CORNERS, "",
        "beol metal interconexao vias camadas"),
    box("int.mold", "Resina do encapsulamento", INT, "Resina",
        "fillColor=#4F4F4F;strokeColor=#212529;fontColor=#FFFFFF;",
        "", (260, 140), "resina molding encapsulamento"),
    box("int.diepad", "Base do die (die pad)", INT, "", "fillColor=#C0C0C0;strokeColor=#808080;", "", (140, 100),
        "die pad paddle leadframe"),
    box("int.die", "Die", INT, "Die", "fillColor=#6D28D9;strokeColor=#4C1D95;fontColor=#FFFFFF;", "", (100, 80),
        "die pastilha silicio"),
    box("int.region", "Região funcional do die", INT, "Bloco", VIOLET, "", (60, 40), "regiao funcional die bloco"),
    sym("int.lead", "Terminal (lead)", INT, (20, 60), ["fill #C0C0C0", "stroke #808080",
        "f M 3 0 L 17 0 L 17 30 L 14 60 L 6 60 L 3 30 Z"], [(.5, 0), (.5, 1)], "", "terminal lead leadframe"),
    sym("int.bondpad", "Pad de solda", INT, (20, 20), ["fill #F5C26B", "stroke #B87333", "r 2 2 16 16"], [(.5, .5)],
        "", "pad bond solda"),
    PaletteEntry("int.bond", "Fio de ouro (bond wire)", INT, "edge",
                 "edgeStyle=none;curved=1;html=1;endArrow=oval;startArrow=oval;startFill=1;endFill=1;startSize=4;"
                 "endSize=4;strokeWidth=2;strokeColor=#C98A00;", keywords="fio ouro bond wire"),
    sym("int.balls", "Esferas de solda", INT, (200, 20), ["fill #C0C0C0", "stroke #808080",
        *(f"e {1 + 20 * i} 1 18 18" for i in range(10))], [(.5, 0), (.5, 1)], "", "esferas solda bga"),
    box("int.heatsink", "Dissipador (IHS)", INT, "IHS", "fillColor=#D3D3D3;strokeColor=#808080;", "", (260, 30),
        "dissipador ihs calor"),
    box("int.tim", "Interface térmica (TIM)", INT, "TIM", "fillColor=#FFC107;strokeColor=#B58900;", "", (200, 16),
        "tim pasta termica cola"),
)

# =============================================================================== porta lógica CMOS


def _mos(kind: str, x: float, y: float, label: str = "") -> list[str]:
    """Transistor 20×40: porta em (x, y), dreno/fonte em (x+20, y∓20)."""
    a, b, c = x + 8, x + 12, x + 20
    gate = [f"s M {x} {y} L {x + 2} {y}", f"l {x + 2} {y - 3} 6 6"] if kind == "p" else [f"s M {x} {y} L {a} {y}"]
    return [*gate, f"s M {a} {y - 9} L {a} {y + 9} M {b} {y - 8} L {c} {y - 8} L {c} {y - 20} "
            f"M {b} {y + 8} L {c} {y + 8} L {c} {y + 20}", "w 2", f"s M {b} {y - 11} L {b} {y + 11}", "w 1",
            *([f"t {x - 3} {y} 10 right {label}"] if label else [])]


def _rails(vdd: float, gnd: float, height: float) -> list[str]:
    """Barra de VDD no topo e símbolo de terra na base."""
    return [f"s M {vdd - 10} 6 L {vdd + 10} 6 M {vdd} 6 L {vdd} 20", f"t {vdd + 14} 7 9 left VDD",
            f"s M {gnd} {height - 20} L {gnd} {height - 10} M {gnd - 10} {height - 10} L {gnd + 10} {height - 10} "
            f"M {gnd - 6} {height - 6} L {gnd + 6} {height - 6} M {gnd - 2} {height - 2} L {gnd + 2} {height - 2}"]


def _network(transistors: Sequence[tuple[str, float, float, str]], wires: str, out_y: float, height: float,
             vdd: float, gnd: float) -> tuple[list[str], list[Pin]]:
    """Rede de transistores com as portas rotuladas (160 de largura, saída à direita)."""
    ops = [op for kind, x, y, label in transistors for op in _mos(kind, x, y, label)]
    ops += [f"s {wires} M 100 {out_y} L 160 {out_y}", f"d 100 {out_y} 3", f"t 150 {out_y - 8} 10 center Y",
            *_rails(vdd, gnd, height)]
    pins: list[Pin] = [(x / 160, y / height) for _k, x, y, _l in transistors]
    return ops, [*pins, (1, out_y / height), (vdd / 160, 0.02), (gnd / 160, 1)]


_AOI = _network([("p", 20, 50, "A"), ("p", 80, 50, "B"), ("p", 80, 100, "C"), ("n", 20, 160, "A"), ("n", 20, 200, "B"),
                 ("n", 80, 160, "C")],
                "M 40 30 L 40 20 L 100 20 L 100 30 M 40 70 L 40 80 L 100 80 M 100 70 L 100 80 M 100 120 L 100 140 "
                "M 40 140 L 40 130 L 100 130 M 40 220 L 40 230 L 100 230 L 100 180", 130, 250, 70, 70)
_OAI = _network([("p", 20, 50, "A"), ("p", 20, 90, "B"), ("p", 80, 50, "C"), ("n", 20, 150, "A"), ("n", 80, 150, "B"),
                 ("n", 80, 200, "C")],
                "M 40 30 L 40 20 L 100 20 L 100 30 M 100 70 L 100 130 M 40 110 L 40 130 M 40 120 L 100 120 "
                "M 40 170 L 40 180 L 100 180 M 100 170 L 100 180 M 100 220 L 100 230", 120, 250, 70, 100)
_XOR = _network([("p", 20, 50, "A"), ("p", 20, 90, "B̅"), ("p", 80, 50, "A̅"), ("p", 80, 90, "B"), ("n", 20, 150, "A"),
                 ("n", 20, 190, "B"), ("n", 80, 150, "A̅"), ("n", 80, 190, "B̅")],
                "M 40 30 L 40 20 L 100 20 L 100 30 M 40 110 L 40 130 M 100 110 L 100 130 M 40 120 L 100 120 "
                "M 40 210 L 40 220 L 100 220 L 100 210 M 70 220 L 70 230", 120, 250, 70, 70)
_C2MOS = _network([("p", 80, 40, "A"), ("p", 80, 80, "E̅N̅"), ("n", 80, 120, "EN"), ("n", 80, 160, "A")],
                  "M 100 180 L 100 180", 100, 200, 100, 100)
_MOS_TERMINALS: tuple[Pin, ...] = ((0, .5), (1, 0), (1, 1))

CMOS: tuple[PaletteEntry, ...] = (
    sym("cmos.nmos", "Transistor NMOS (chave)", CM, (20, 40), _mos("n", 0, 20), _MOS_TERMINALS, "", "nmos transistor"),
    sym("cmos.pmos", "Transistor PMOS (chave)", CM, (20, 40), _mos("p", 0, 20), _MOS_TERMINALS, "", "pmos transistor"),
    sym("cmos.vdd", "VDD", CM, (40, 20), ["s M 10 6 L 30 6 M 20 6 L 20 20"], [(.5, 1)], "VDD", "vdd alimentacao",
        "html=1;verticalLabelPosition=top;verticalAlign=bottom;align=center;"),
    sym("cmos.gnd", "GND / VSS", CM, (40, 20), ["s M 20 0 L 20 10 M 10 10 L 30 10 M 14 14 L 26 14 M 18 18 L 22 18"],
        [(.5, 0)], "", "gnd vss terra"),
    sym("cmos.inv", "Inversor CMOS", CM, (90, 160),
        [*_mos("p", 30, 50), *_mos("n", 30, 110), *_rails(50, 50, 160),
         "s M 50 20 L 50 30 M 50 70 L 50 90 M 50 130 L 50 140 M 50 80 L 90 80 M 30 50 L 20 50 L 20 110 L 30 110 "
         "M 0 80 L 20 80", "d 20 80 3", "d 50 80 3", "t 6 72 10 center A", "t 82 72 10 center Y"],
        [(0, .5), (1, .5), (5 / 9, 0.04), (5 / 9, 1)], "", "inversor not cmos"),
    sym("cmos.nand2", "NAND2 CMOS", CM, (140, 210),
        [*_mos("p", 20, 50), *_mos("p", 80, 50), *_mos("n", 80, 110), *_mos("n", 80, 150), *_rails(70, 100, 210),
         "s M 40 30 L 40 20 L 100 20 L 100 30 M 40 70 L 40 80 L 140 80 M 100 70 L 100 90 M 100 170 L 100 190 "
         "M 0 110 L 80 110 M 10 110 L 10 50 L 20 50 M 0 150 L 80 150 M 60 150 L 60 50 L 80 50", "d 10 110 3",
         "d 60 150 3", "d 100 80 3", "t 4 102 10 center A", "t 4 142 10 center B", "t 132 72 10 center Y"],
        [(0, 110 / 210), (0, 150 / 210), (1, 80 / 210), (.5, .03), (100 / 140, 1)], "", "nand cmos"),
    sym("cmos.nor2", "NOR2 CMOS", CM, (140, 210),
        [*_mos("p", 80, 50), *_mos("p", 80, 90), *_mos("n", 20, 150), *_mos("n", 80, 150), *_rails(100, 70, 210),
         "s M 100 20 L 100 30 M 100 110 L 100 130 M 40 130 L 40 120 L 140 120 M 40 170 L 40 180 L 100 180 L 100 170 "
         "M 70 180 L 70 190 M 0 50 L 80 50 M 10 50 L 10 150 L 20 150 M 0 90 L 80 90 M 60 90 L 60 150 L 80 150",
         "d 10 50 3", "d 60 90 3", "d 100 120 3", "t 4 42 10 center A", "t 4 82 10 center B", "t 132 112 10 center Y"],
        [(0, 50 / 210), (0, 90 / 210), (1, 120 / 210), (100 / 140, .03), (.5, 1)], "", "nor cmos"),
    sym("cmos.aoi21", "AOI21 (AB+C)' CMOS", CM, (160, 250), *_AOI, "", "aoi21 porta complexa"),
    sym("cmos.oai21", "OAI21 ((A+B)C)' CMOS", CM, (160, 250), *_OAI, "", "oai21 porta complexa"),
    sym("cmos.xor2", "XOR2 CMOS", CM, (160, 250), *_XOR, "", "xor cmos"),
    sym("cmos.tristate", "Inversor tri-state CMOS", CM, (160, 200), *_C2MOS, "", "tristate c2mos"),
    sym("cmos.tgate", "Porta de transmissão", CM, (80, 80),
        ["f M 20 20 L 20 60 L 60 40 Z", "f M 60 20 L 60 60 L 20 40 Z",
         "s M 0 40 L 20 40 M 60 40 L 80 40 M 40 0 L 40 24 M 40 50 L 40 80", "l 37 24 6 6", "t 46 6 9 left E̅N̅",
         "t 46 74 9 left EN"], _CORNERS, "", "transmission gate chave"),
    sym("cmos.sram6t", "Célula SRAM 6T", CM, (240, 140),
        ["s M 20 0 L 20 140 M 220 0 L 220 140 M 0 10 L 240 10 M 50 10 L 50 52 M 190 10 L 190 52 "
         "M 38 52 L 62 52 M 178 52 L 202 52 M 20 70 L 42 70 L 42 58 M 58 58 L 58 70 L 80 70 M 220 70 L 198 70 "
         "L 198 58 M 182 58 L 182 70 L 160 70", "w 2", "s M 36 58 L 64 58 M 176 58 L 204 58", "w 1",
         "f M 105 38 L 105 62 L 129 50 Z", "e 129 47 6 6", "f M 135 78 L 135 102 L 111 90 Z", "e 105 87 6 6",
         "s M 80 50 L 105 50 M 135 50 L 160 50 M 160 50 L 160 90 L 135 90 M 105 90 L 80 90 L 80 50", "d 80 70 3",
         "d 160 70 3", "d 50 10 3", "d 190 10 3", "t 8 20 9 center WL", "t 14 130 9 right BL", "t 226 130 9 left B̅L̅",
         "t 90 42 9 center Q", "t 150 42 9 center Q̅"], [(0, 1 / 14), (1, 1 / 14), (1 / 12, 0), (1 / 12, 1),
         (11 / 12, 0), (11 / 12, 1)], "", "sram 6t celula memoria"),
    sym("cmos.dram", "Célula DRAM 1T1C", CM, (120, 110),
        ["s M 20 0 L 20 110 M 0 10 L 120 10 M 55 10 L 55 42 M 43 42 L 67 42 M 20 60 L 46 60 L 46 48 M 64 48 L 64 60 "
         "L 90 60 L 90 74 M 90 82 L 90 94 M 80 94 L 100 94 M 84 98 L 96 98 M 88 102 L 92 102", "w 2",
         "s M 40 48 L 70 48 M 76 74 L 104 74 M 76 82 L 104 82", "w 1", "d 55 10 3", "d 20 60 3", "t 8 20 9 center WL",
         "t 14 100 9 right BL"], [(0, 1 / 11), (1, 1 / 11), (1 / 6, 0), (1 / 6, 1)], "", "dram 1t1c celula memoria"),
    box("cmos.pun", "Rede pull-up (PUN)", CM, "Rede pull-up<br>(PMOS)", ORANGE, "PUN", (120, 60), "pull up pun rede"),
    box("cmos.pdn", "Rede pull-down (PDN)", CM, "Rede pull-down<br>(NMOS)", GREEN, "PDN", (120, 60),
        "pull down pdn rede"),
    sym("cmos.load", "Capacitância de carga", CM, (40, 50),
        ["s M 20 0 L 20 18 M 20 26 L 20 38 M 10 38 L 30 38 M 14 42 L 26 42 M 18 46 L 22 46", "w 2",
         "s M 6 18 L 34 18 M 6 26 L 34 26"], [(.5, 0)], "CL", "carga capacitancia"),
)

# =============================================================================== microarquitetura


def _queue(key: str, title: str, value: str, color: str, keywords: str, cells: int = 8,
           size: tuple[int, int] = (200, 40)) -> PaletteEntry:
    """Fila/tabela: faixa de células com o nome embaixo."""
    w, h = size
    step = w / cells
    ops = [f"r 0 0 {w} {h}", "s " + " ".join(f"M {step * i:g} 0 L {step * i:g} {h}" for i in range(1, cells))]
    return sym(key, title, UA, size, ops, _CORNERS, value, keywords, BELOW + "fontStyle=1;" + color)


UARCH: tuple[PaletteEntry, ...] = (
    frame("ua.core", "Núcleo (moldura)", UA, "Núcleo", (640, 480), GRAY, "µA", "nucleo core microarquitetura"),
    frame("ua.frontend", "Front-end", UA, "Front-end", (600, 130), BLUE, "FE", "front end busca decodificacao"),
    frame("ua.backend", "Execução fora de ordem", UA, "Execução fora de ordem", (600, 180), ORANGE, "OoO",
          "back end execucao ooo"),
    frame("ua.memory", "Subsistema de memória", UA, "Subsistema de memória", (600, 120), GREEN, "MEM", "memoria"),
    box("ua.fetch", "Unidade de busca", UA, "Busca (fetch)", BLUE, "IF", (120, 40), "busca fetch"),
    box("ua.bpu", "Preditor de desvios (BPU)", UA, "Preditor de desvios", BLUE, "BP", (120, 40),
        "desvio branch bpu tage"),
    box("ua.btb", "BTB / RAS", UA, "BTB / RAS", BLUE, "BTB", (100, 40), "btb ras alvo"),
    box("ua.l1i", "Cache L1 de instruções", UA, "L1-I 32 KB", GREEN, "L1I", (120, 40), "cache instrucoes l1i"),
    box("ua.itlb", "ITLB", UA, "ITLB", GREEN, "TLB", (80, 40), "itlb tlb"),
    box("ua.decode", "Decodificadores", UA, "Decodificação", BLUE, "DEC", (120, 40), "decodificador decode"),
    box("ua.uopcache", "Cache de µops", UA, "Cache de µops", GREEN, "µop", (120, 40), "uop cache dsb"),
    _queue("ua.uopq", "Fila de µops", "Fila de µops", BLUE, "fila uop queue idq"),
    box("ua.rename", "Renomeação / alocação (RAT)", UA, "Renomeação (RAT)", VIOLET, "RAT", (160, 40),
        "rename rat renomeacao"),
    _queue("ua.rob", "Buffer de reordenação (ROB)", "ROB", VIOLET, "rob reorder buffer", 10, (300, 40)),
    _queue("ua.sched", "Escalonador (RS)", "Escalonador", VIOLET, "scheduler reservation station issue", 10, (300, 40)),
    box("ua.prf", "Banco de registradores físicos", UA, "Registradores físicos (PRF)", VIOLET, "PRF", (180, 40),
        "prf registradores fisicos"),
    box("ua.port", "Porta de execução", UA, "P0", GRAY, "P0", (40, 30), "porta execucao port"),
    box("ua.alu", "ALU inteira", UA, "ALU", ORANGE, "ALU", (60, 40), "alu inteiro"),
    box("ua.mul", "Multiplicador / divisor", UA, "MUL / DIV", ORANGE, "MUL", (80, 40), "mul div"),
    box("ua.fpu", "FPU / SIMD", UA, "FPU / SIMD", ORANGE, "FPU", (80, 40), "fpu simd vetor avx"),
    box("ua.bru", "Unidade de desvio", UA, "Desvio", ORANGE, "BR", (60, 40), "branch unit desvio"),
    box("ua.agu", "AGU (endereços)", UA, "AGU", ORANGE, "AGU", (60, 40), "agu load store endereco"),
    _queue("ua.ldq", "Fila de cargas (LDQ)", "Load queue", GREEN, "load queue carga", 6, (140, 30)),
    _queue("ua.stq", "Fila de armazenamento (STQ)", "Store queue", GREEN, "store queue", 6, (140, 30)),
    box("ua.l1d", "Cache L1 de dados", UA, "L1-D 32 KB", GREEN, "L1D", (120, 40), "cache dados l1d"),
    box("ua.dtlb", "DTLB / STLB", UA, "DTLB / STLB", GREEN, "TLB", (100, 40), "dtlb stlb tlb"),
    box("ua.mshr", "MSHR / buffers de linha", UA, "MSHR", GREEN, "MS", (80, 40), "mshr line fill buffer"),
    box("ua.prefetch", "Pré-busca (prefetcher)", UA, "Prefetcher", GREEN, "PF", (100, 40), "prefetch pre busca"),
    box("ua.l2", "Cache L2 unificada", UA, "L2 1 MB", GREEN, "L2", (200, 40), "cache l2"),
    box("ua.retire", "Retirada (commit)", UA, "Retirada", VIOLET, "RET", (120, 40), "retire commit"),
    box("ua.cdb", "Barramento de resultados (CDB)", UA, "Barramento de resultados", CYAN, "CDB", (400, 24),
        "cdb common data bus bypass"),
)

# =============================================================================== die shot
_CORE = ("#5B3FA8", "#7C5CD6", "#4A2F8F", "#8F78E0", "#3E7CB1", "#B08BD9")
_GPU = ("#0F7C7B", "#1AA6A4", "#0B5F66", "#38C6B4", "#2B8FA3")
_LOGIC = ("#3B4A7A", "#51649C", "#2D3A63", "#7284B8", "#8A6FAE")
_NPU = ("#B5651D", "#D98836", "#8F4B12", "#E8A75B")


def _floorplan(seed: int, x: float, y: float, w: float, h: float, colors: Sequence[str], depth: int) -> list[str]:
    """Textura de blocos: divide a área ao meio várias vezes e pinta cada parte (sempre igual para a mesma semente)."""
    random = Random(seed)
    ops: list[str] = []

    def split(x: float, y: float, w: float, h: float, level: int) -> None:
        if level == 0 or min(w, h) < 9:
            ops.extend((f"fill {random.choice(colors)}", f"r {x:.4g} {y:.4g} {w:.4g} {h:.4g}"))
            return
        part = random.uniform(0.32, 0.68)
        if w > h:
            split(x, y, w * part, h, level - 1)
            split(x + w * part, y, w * (1 - part), h, level - 1)
        else:
            split(x, y, w, h * part, level - 1)
            split(x, y + h * part, w, h * (1 - part), level - 1)

    split(x, y, w, h, depth)
    return ops


def _sram(x: float, y: float, w: float, h: float, nx: int, ny: int) -> list[str]:
    """Bancos de SRAM: retângulos regulares com a faixa de decodificadores no meio."""
    ops = ["fill #C9A227", "stroke #7A5F0C"]
    bw, bh = w / nx, h / ny
    for i in range(nx):
        for j in range(ny):
            bx, by = x + i * bw, y + j * bh
            ops += [f"r {bx + 1:.4g} {by + 1:.4g} {bw - 2:.4g} {bh - 2:.4g}",
                    f"s M {bx + bw / 2:.4g} {by + 1:.4g} L {bx + bw / 2:.4g} {by + bh - 1:.4g}"]
    return ops


def _grid(x: float, y: float, w: float, h: float, nx: int, ny: int, colors: Sequence[str]) -> list[str]:
    ops = []
    cw, ch = w / nx, h / ny
    for color_index, color in enumerate(colors):
        ops.append(f"fill {color}")
        ops += [f"r {x + i * cw:.4g} {y + j * ch:.4g} {cw * .88:.4g} {ch * .84:.4g}"
                for i in range(nx) for j in range(ny) if (i * 3 + j) % len(colors) == color_index]
    return ops


_DIE_LABEL = "html=1;align=center;verticalAlign=middle;fontStyle=1;fontColor=#FFFFFF;fontSize=12;"
_DARK = "stroke #1C1C2E"


def _tile(key: str, title: str, value: str, size: tuple[int, int], ops: Sequence[str], keywords: str) -> PaletteEntry:
    return sym(key, title, DS, size, ["w 0.6", _DARK, *ops], _CORNERS, value, f"die shot {keywords}", _DIE_LABEL)


def _core_ops() -> list[str]:
    return ["fill #2A2450", "r 0 0 120 100", *_floorplan(7, 3, 3, 82, 94, _CORE, 5), *_sram(88, 4, 29, 92, 2, 6)]


def _die_ops() -> list[str]:
    pads = [f"r {x} {y} 8 6" for x in range(20, 572, 16) for y in (4, 410)]
    pads += [f"r {x} {y} 6 8" for y in range(20, 396, 16) for x in (4, 590)]
    return ["fill #1B2238", "stroke #0D1220", "r 0 0 600 420", "fill #C0A060", "stroke #6B5520", *pads,
    "stroke #4B5A8A",
            "fill #232C4A", "r 14 14 572 392"]


_T_CORE = _tile("die.core", "Núcleo de CPU", "CPU", (120, 100), _core_ops(), "nucleo cpu core")
_T_SRAM = _tile("die.sram", "Banco de SRAM / L3", "L3", (200, 80),
                ["fill #4A3B0A", "r 0 0 200 80", *_sram(2, 2, 196, 76, 10, 4)], "sram cache l3")
_T_GPU = _tile("die.gpu", "GPU (matriz de shaders)", "GPU", (180, 180),
               ["fill #07383B", "r 0 0 180 180", *_grid(4, 4, 174, 174, 9, 10, _GPU)], "gpu shader")
_T_NPU = _tile("die.npu", "NPU (matriz sistólica)", "NPU", (120, 120),
               ["fill #4A2608", "r 0 0 120 120", *_grid(3, 3, 116, 82, 12, 9, _NPU), *_sram(3, 88, 114, 29, 6, 2)],
               "npu ia sistolica")
_T_PHY = _tile("die.phy", "PHY de memória (DDR)", "DDR PHY", (240, 40),
               ["fill #14323F", "r 0 0 240 40", *_grid(2, 2, 237, 22, 24, 2, ("#3E7CB1", "#2B5F8A")),
                *_grid(2, 26, 237, 13, 12, 1, ("#9DB4C0",))], "ddr phy memoria")
_T_IO = _tile("die.io", "E/S de alta velocidade", "E/S", (40, 200),
              ["fill #14323F", "r 0 0 40 200", *_grid(2, 2, 24, 197, 2, 16, ("#4E8FA8", "#2F6B82")),
               *_grid(27, 2, 13, 197, 1, 8, ("#9DB4C0",))], "io serdes pcie usb")
_T_LOGIC = _tile("die.logic", "Mar de portas (lógica)", "Lógica", (140, 100),
                 _floorplan(21, 0, 0, 140, 100, _LOGIC, 6), "logica sintetizada uncore")


def _child(entry: PaletteEntry, x: float, y: float, value: str | None = None, w: float = 0, h: float = 0) -> ChildSpec:
    return ChildSpec(entry.style, entry.value if value is None else value, x, y, w or entry.width, h or entry.height)


DIE_SHOT: tuple[PaletteEntry, ...] = (
    PaletteEntry("die.full", "Die shot completo (modelo)", DS, "vertex",
                 sym("x", "x", DS, (600, 420), ["w 0.6", *_die_ops()], _CORNERS).style, "", 600, 420,
                 (_child(_T_PHY, 60, 22), _child(_T_PHY, 310, 22), _child(_T_CORE, 60, 72, "CPU 0"),
                  _child(_T_CORE, 185, 72, "CPU 1"), _child(_T_CORE, 60, 262, "CPU 2"),
                  _child(_T_CORE, 185, 262, "CPU 3"),
                  _child(_T_SRAM, 60, 177, "L3", 245), _child(_T_GPU, 312, 72, "GPU", 238, 170),
                  _child(_T_NPU, 312, 248, "NPU", 120, 114), _child(_T_LOGIC, 438, 248, "Uncore", 112, 114),
                  _child(_T_IO, 16, 72, None, 38, 290), _child(_T_PHY, 60, 366, "PCIe / USB", 490, 36)),
                 "die shot completo modelo chip foto"),
    sym("die.base", "Die (base com pads)", DS, (600, 420), ["w 0.6", *_die_ops()], _CORNERS, "",
        "die shot base silicio pads"),
    _T_CORE, _T_SRAM, _T_GPU, _T_NPU, _T_PHY, _T_IO, _T_LOGIC,
    _tile("die.ecore", "Núcleo eficiente", "E-core", (60, 60),
          ["fill #2A2450", "r 0 0 60 60", *_floorplan(5, 2, 2, 40, 56, _CORE, 4), *_sram(44, 2, 14, 56, 1, 5)],
          "nucleo eficiente e-core"),
    _tile("die.analog", "Bloco analógico / PLL", "PLL", (80, 80),
          ["fill #3A3F2B", "r 0 0 80 80", "stroke #E0C36A", "w 3", _spiral(3, 60, 7), "w 0.6", _DARK,
           *_grid(62, 4, 16, 74, 1, 6, ("#8FA05A", "#6C7D3E")), *_grid(4, 62, 54, 16, 5, 1, ("#8FA05A",))],
          "analogico pll indutor"),
    _tile("die.interconnect", "Interconexão / NoC", "NoC", (240, 30),
          ["fill #23304F", "r 0 0 240 30", "stroke #7FA0D8",
           "s " + " ".join(f"M 0 {3 + 3 * i} L 240 {3 + 3 * i}" for i in range(9)), _DARK,
           *_grid(20, 5, 210, 24, 5, 1, ("#51649C",))], "noc interconexao malha anel"),
    sym("die.wafer", "Wafer", DS, (240, 240),
        ["fill #6F7FA8", "stroke #2D3A63", "e 0 0 240 240", "fill #A78BFA", "w 0.6",
         *(f"r {x + 120} {y + 120} 22 18" for x in range(-108, 108, 24) for y in range(-110, 110, 20)
           if max(abs(x), abs(x + 22)) ** 2 + max(abs(y), abs(y + 18)) ** 2 < 113 ** 2)], _CORNERS, "Wafer",
        "wafer bolacha silicio"),
    PaletteEntry("die.highlight", "Realce de região", DS, "vertex",
                 f"rounded=0;{INSIDE}fillColor=#0D6EFD;fillOpacity=25;strokeColor=#FFFFFF;strokeWidth=2;"
                 "fontColor=#FFFFFF;fontStyle=1;fontSize=14;", "Região", 160, 100,
                 keywords="die shot realce destaque overlay anotacao"),
    PaletteEntry("die.label", "Rótulo de região", DS, "vertex",
                 f"rounded=1;{INSIDE}fillColor=#212529;strokeColor=#FFFFFF;fontColor=#FFFFFF;fontStyle=1;", "Rótulo",
                 100, 26, keywords="die shot rotulo legenda"),
    PaletteEntry("die.callout", "Linha de chamada", DS, "edge",
                 "edgeStyle=none;html=1;endArrow=oval;endFill=1;endSize=5;strokeColor=#FE7D05;strokeWidth=2;",
                 keywords="die shot chamada anotacao"),
    sym("die.scale", "Barra de escala", DS, (100, 20), ["w 2", "s M 0 4 L 0 16 M 100 4 L 100 16 M 0 10 L 100 10"],
        SIDES,
        "1 mm", "die shot escala medida"),
)

LEVEL_CATEGORIES: tuple[PaletteCategory, ...] = (
    PaletteCategory(LM, "Layout – Máscaras do CI"),
    PaletteCategory(LP, "Layout – Placa (PCB)"),
    PaletteCategory(INT, "Interior de um CI"),
    PaletteCategory(CM, "Porta Lógica CMOS"),
    PaletteCategory(UA, "Microarquitetura"),
    PaletteCategory(DS, "Die shot"),
)
LEVEL_ENTRIES: tuple[PaletteEntry, ...] = (*LAYOUT_MASK, *LAYOUT_PCB, *INTERIOR, *CMOS, *UARCH, *DIE_SHOT)
