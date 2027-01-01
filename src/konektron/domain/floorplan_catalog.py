"""Pacote de planta baixa de imóveis: paredes, aberturas, móveis, instalações e cotas.

Escala: 1 unidade do diagrama = 1 cm (uma porta de 80 cm tem 80 de largura). Os símbolos são
stencils do draw.io, então abrem lá com o mesmo desenho e giram com Ctrl+R.
"""

from __future__ import annotations

from collections.abc import Sequence

from konektron.domain.catalog import DiagramType, PaletteCategory, PaletteEntry
from konektron.domain.circuit_shapes import BELOW, INSIDE, sym
from konektron.domain.stencil import Pin

EST, ABE, MOV, COZ, INS, COT = ("pb_estrutura", "pb_aberturas", "pb_moveis", "pb_cozinha_banho", "pb_instalacoes",
                                "pb_cotas")
WALL = 15  # espessura da parede
INK = "#343A40"
WALL_COLOR = "#495057"
FURNITURE = f"fillColor=#FFFFFF;strokeColor={INK};"
SOLID = f"fillColor={WALL_COLOR};strokeColor={WALL_COLOR};"
WET = "fillColor=#E7F5FA;strokeColor=#017A9F;"
WOOD = "fillColor=#F6E7D3;strokeColor=#8A5A2B;"
GREEN = "fillColor=#DDF3E4;strokeColor=#2B7A4B;"
RED = "#C92A2A"
ELECTRIC = f"fillColor=#FFFFFF;strokeColor={RED};"
ABOVE = "html=1;verticalLabelPosition=top;verticalAlign=bottom;align=center;"
CENTER: tuple[Pin, ...] = ((0.5, 0), (1, 0.5), (0.5, 1), (0, 0.5))
_K = 0.5523  # aproximação de 1/4 de círculo por uma curva de Bézier


def _item(key: str, title: str, category: str, size: tuple[float, float], ops: Sequence[str], keywords: str = "",
          color: str = FURNITURE, value: str = "", style: str = BELOW, pins: Sequence[Pin] = ()) -> PaletteEntry:
    return sym(f"pb.{key}", title, category, size, ops, pins, value, f"planta baixa {keywords}", style + color)


def _rect(key: str, title: str, category: str, size: tuple[float, float], style: str, value: str = "",
          keywords: str = "", badge: str = "") -> PaletteEntry:
    return PaletteEntry(f"pb.{key}", title, category, "vertex", f"rounded=0;{INSIDE}{style}", value, *size,
                        keywords=f"planta baixa {keywords}", badge=badge)


def _room(key: str, title: str, value: str, size: tuple[float, float], fill: str, keywords: str) -> PaletteEntry:
    """Ambiente fechado: as medidas são no eixo das paredes."""
    style = f"verticalAlign=top;spacingTop=12;fontStyle=1;strokeWidth={WALL};strokeColor={WALL_COLOR};fillColor={fill};"
    return _rect(key, title, EST, size, style, value, keywords)


def _pipe(key: str, title: str, style: str, keywords: str) -> PaletteEntry:
    return PaletteEntry(f"pb.{key}", title, INS, "edge", f"html=1;rounded=0;endArrow=none;{style}",
                        keywords=f"planta baixa {keywords}")


# =============================================================================== aberturas
def _leaf(hinge: float, tip: float) -> list[str]:
    """Folha aberta a 90° e o arco de giro, com a dobradiça em ``hinge`` e a batida em ``tip``."""
    radius = abs(tip - hinge)
    sign = 1 if tip > hinge else -1
    return [f"r {hinge if sign > 0 else hinge - 4:g} 0 4 {radius:g}",
            f"s M {hinge:g} 0 C {hinge + sign * radius * _K:g} 0 {tip:g} {radius * (1 - _K):g} {tip:g} {radius:g}"]


def _gap(width: float, y: float) -> list[str]:
    """Vão que cobre a parede, com os batentes."""
    return ["fill #FFFFFF", "stroke #FFFFFF", f"r 0 {y:g} {width:g} {WALL}", f"stroke {INK}",
            f"s M 0 {y:g} L 0 {y + WALL:g} M {width:g} {y:g} L {width:g} {y + WALL:g}"]


def _door(key: str, title: str, width: int, *, right: bool = False) -> PaletteEntry:
    hinge, tip = (width, 0) if right else (0, width)
    return _item(key, title, ABE, (width, width + WALL), [*_gap(width, width), *_leaf(hinge, tip)],
                 f"porta abrir giro {width} cm")


def _window(key: str, title: str, width: int, keywords: str) -> PaletteEntry:
    return _item(key, title, ABE, (width, WALL), [
        f"r 0 0 {width} {WALL}", f"s M 0 5 L {width} 5 M 0 10 L {width} 10"], f"janela {keywords}")


OPENINGS: tuple[PaletteEntry, ...] = (
    _door("door80", "Porta 80 (esquerda)", 80),
    _door("door80r", "Porta 80 (direita)", 80, right=True),
    _door("door70", "Porta 70 (esquerda)", 70),
    _door("door70r", "Porta 70 (direita)", 70, right=True),
    _door("door90", "Porta 90 – acessível", 90),
    _item("double_door", "Porta dupla 160", ABE, (160, 80 + WALL),
          [*_gap(160, 80), *_leaf(0, 80), *_leaf(160, 80)], "porta duas folhas entrada"),
    _item("sliding_door", "Porta de correr 160", ABE, (160, WALL),
          [*_gap(160, 0), "r 0 2 85 5", "r 75 8 85 5"], "porta correr varanda vidro"),
    _item("pocket_door", "Porta embutida 80", ABE, (160, WALL),
          ["fill #FFFFFF", f"stroke {INK}", f"r 0 0 80 {WALL}", "stroke #FFFFFF", f"r 80 0 80 {WALL}",
           f"stroke {INK}", f"s M 160 0 L 160 {WALL}", "dash", "r 5 5 75 5", "solid", "r 80 5 45 5"],
          "porta embutir correr"),
    _item("folding_door", "Porta camarão 80", ABE, (80, 40 + WALL),
          [*_gap(80, 40), "w 3", "s M 1 40 L 20 4 L 40 40 L 60 4 L 79 40"], "porta sanfonada articulada"),
    _item("garage_door", "Portão de garagem 300", ABE, (300, WALL),
          [*_gap(300, 0), "dash", "s M 0 7.5 L 300 7.5"], "portao garagem basculante"),
    _window("window120", "Janela 120", 120, "correr 120"),
    _window("window200", "Janela 200", 200, "ampla 200"),
    _window("window60", "Janela 60 – basculante", 60, "banheiro basculante maxim-ar"),
    _item("opening", "Vão livre 100", ABE, (100, WALL),
          ["fill #FFFFFF", "stroke #FFFFFF", f"r 0 0 100 {WALL}", f"stroke {INK}",
           f"s M 0 0 L 0 {WALL} M 100 0 L 100 {WALL}", "dash", f"s M 0 0 L 100 0 M 0 {WALL} L 100 {WALL}"],
          "abertura passagem arco"),
)

# =============================================================================== paredes e ambientes
_TREADS = " ".join(f"M 0 {y} L 90 {y}" for y in range(28, 280, 28))

STRUCTURE: tuple[PaletteEntry, ...] = (
    _room("room", "Ambiente", "Sala<br>12 m²", (400, 300), "#FFFFFF", "comodo sala quarto parede"),
    _room("room_wet", "Área molhada", "Banheiro<br>3 m²", (200, 150), "#E7F5FA", "banheiro cozinha lavanderia comodo"),
    _room("room_out", "Área externa coberta", "Varanda<br>6 m²", (400, 150), "#EDF7EF", "varanda garagem comodo"),
    _rect("wall_h", "Parede horizontal", EST, (300, WALL), SOLID, keywords="alvenaria"),
    _rect("wall_v", "Parede vertical", EST, (WALL, 300), SOLID, keywords="alvenaria"),
    _item("wall_l", "Canto de paredes (L)", EST, (200, 200),
          [f"f M 0 0 L 200 0 L 200 {WALL} L {WALL} {WALL} L {WALL} 200 L 0 200 Z"], "parede quina", SOLID),
    _item("wall_t", "Encontro de paredes (T)", EST, (200, 200),
          [f"f M 0 0 L 200 0 L 200 {WALL} L 107.5 {WALL} L 107.5 200 L 92.5 200 L 92.5 {WALL} L 0 {WALL} Z"],
          "parede", SOLID),
    _rect("drywall", "Divisória (drywall)", EST, (300, 8), f"fillColor=#CED4DA;strokeColor={WALL_COLOR};",
          keywords="parede leve gesso"),
    _item("half_wall", "Meia parede", EST, (200, WALL),
          [f"r 0 0 200 {WALL}", f"s M 0 0 L 200 {WALL} M 0 {WALL} L 200 0"], "mureta"),
    _item("railing", "Guarda-corpo", EST, (200, 8),
          ["r 0 0 200 8", "s M 50 0 L 50 8 M 100 0 L 100 8 M 150 0 L 150 8"], "grade sacada varanda"),
    _rect("column", "Pilar quadrado", EST, (30, 30), SOLID, keywords="coluna estrutura"),
    _item("column_round", "Pilar redondo", EST, (30, 30), ["e 0 0 30 30"], "coluna estrutura", SOLID),
    _item("stairs", "Escada reta", EST, (90, 280),
          ["r 0 0 90 280", f"s {_TREADS}", "s M 45 266 L 45 14 M 37 28 L 45 14 L 53 28"], "degraus sobe"),
    _item("stairs_u", "Escada em U", EST, (190, 250),
          ["r 0 0 190 250", "r 90 90 10 160",
           "s " + " ".join(f"M 0 {y} L 90 {y} M 100 {y} L 190 {y}" for y in range(90, 250, 28)),
           "s M 45 240 L 45 45 L 145 45 L 145 235 M 137 221 L 145 235 L 153 221"], "degraus patamar"),
    _item("stairs_spiral", "Escada caracol", EST, (150, 150),
          ["e 0 0 150 150", "s M 75 75 L 150 75 M 75 75 L 128 128 M 75 75 L 75 150 M 75 75 L 22 128 "
           "M 75 75 L 0 75 M 75 75 L 22 22 M 75 75 L 75 0 M 75 75 L 128 22", "e 65 65 20 20"], "degraus espiral"),
    _item("ramp", "Rampa", EST, (120, 300),
          ["r 0 0 120 300", "s M 0 300 L 60 0 L 120 300", "t 60 240 14 center i = 8%"], "acessibilidade inclinacao"),
    _item("elevator", "Elevador", EST, (160, 160),
          ["r 0 0 160 160", "r 15 15 130 130", "s M 15 15 L 145 145 M 145 15 L 15 145"], "cabine poco"),
)

# =============================================================================== móveis
_PILLOWS = {1: ["r 15 10 58 32"], 2: ["r 10 10 53 32", "r 75 10 53 32"]}


def _bed(key: str, title: str, width: int, pillows: Sequence[str], keywords: str) -> PaletteEntry:
    return _item(key, title, MOV, (width, 190), [
        f"r 0 0 {width} 190", *pillows, f"s M 0 62 L {width} 62 M 0 78 L {width} 78"], f"cama quarto {keywords}")


def _sofa(key: str, title: str, seats: int) -> PaletteEntry:
    width = 40 + 60 * seats
    cushions = [f"r {20 + 60 * i} 22 60 63" for i in range(seats)]
    return _item(key, title, MOV, (width, 90), [
        f"r 0 0 {width} 90", *cushions, f"r 0 0 {width} 22", "r 0 22 20 68", f"r {width - 20} 22 20 68"],
        f"sofa sala estar {seats} lugares")


def _table(key: str, title: str, size: tuple[int, int], columns: int, keywords: str) -> PaletteEntry:
    """Mesa com ``columns`` cadeiras em cada lado maior."""
    width, height = size
    step = width / columns
    chairs = [f"r {step * (i + 0.5) - 20:g} {y} 40 42" for i in range(columns) for y in (0, height + 38)]
    return _item(key, title, MOV, (width, height + 80), [*chairs, f"r 0 40 {width} {height}"],
                 f"mesa jantar cadeiras {keywords}")


FURNITURE_ITEMS: tuple[PaletteEntry, ...] = (
    _bed("bed_single", "Cama de solteiro", 88, _PILLOWS[1], "solteiro"),
    _bed("bed_double", "Cama de casal", 138, _PILLOWS[2], "casal"),
    _bed("bed_queen", "Cama queen", 158, ["r 12 10 62 32", "r 84 10 62 32"], "casal queen suite"),
    _item("nightstand", "Criado-mudo", MOV, (45, 40), ["r 0 0 45 40", "l 12.5 10 20 20"], "mesa cabeceira quarto"),
    _item("wardrobe", "Guarda-roupa", MOV, (200, 60),
          ["r 0 0 200 60", "s M 100 0 L 100 60 M 0 30 L 200 30",
           "s " + " ".join(f"M {x} 15 L {x + 6} 45" for x in range(15, 190, 20))], "armario closet roupeiro quarto"),
    _sofa("armchair", "Poltrona", 1),
    _sofa("sofa2", "Sofá 2 lugares", 2),
    _sofa("sofa3", "Sofá 3 lugares", 3),
    _item("sofa_l", "Sofá de canto (L)", MOV, (240, 160),
          ["f M 0 0 L 240 0 L 240 90 L 90 90 L 90 160 L 0 160 Z", "s M 22 160 L 22 22 L 240 22",
           "s M 22 90 L 90 90 L 90 22 M 165 22 L 165 90"], "sala estar chaise"),
    _item("coffee_table", "Mesa de centro", MOV, (100, 60), ["r 0 0 100 60", "r 6 6 88 48"], "sala", WOOD),
    _item("tv", "Rack com TV", MOV, (180, 40), ["r 0 0 180 40", f"fill {INK}", "r 30 14 120 6"],
          "televisao painel sala", WOOD),
    _item("rug", "Tapete", MOV, (200, 140), ["r 0 0 200 140", "dash", "r 10 10 180 120"], "sala quarto", WOOD),
    _table("table4", "Mesa 4 lugares", (120, 80), 2, "4"),
    _table("table6", "Mesa 6 lugares", (180, 90), 3, "6"),
    _item("table_round", "Mesa redonda", MOV, (180, 180),
          ["r 70 0 40 42", "r 70 138 40 42", "r 0 70 42 40", "r 138 70 42 40", "e 35 35 110 110"],
          "mesa jantar cadeiras 4"),
    _item("chair", "Cadeira", MOV, (45, 45), ["r 0 5 45 40", "r 0 0 45 8"], "assento"),
    _item("desk", "Escrivaninha", MOV, (120, 105),
          ["r 0 0 120 60", "r 38 5 44 28", "e 38 58 44 44"], "mesa escritorio home office computador"),
    _item("bookcase", "Estante", MOV, (120, 30), ["r 0 0 120 30", "s M 40 0 L 40 30 M 80 0 L 80 30 M 0 0 L 120 30"],
          "livros prateleira escritorio", WOOD),
    _item("car", "Carro", MOV, (180, 420),
          ["f M 20 30 Q 90 -20 160 30 L 170 100 L 170 380 Q 165 415 130 418 L 50 418 Q 15 415 10 380 L 10 100 Z",
           "f M 28 130 Q 90 100 152 130 L 140 175 L 40 175 Z", "f M 40 320 L 140 320 L 150 365 L 30 365 Z",
           "s M 40 175 L 40 320 M 140 175 L 140 320", "r 0 125 10 18", "r 170 125 10 18"],
          "garagem veiculo vaga"),
    _item("plant", "Planta / árvore", MOV, (80, 80),
          ["e 0 0 80 80", "s M 40 40 L 40 4 M 40 40 L 71 22 M 40 40 L 71 58 M 40 40 L 40 76 M 40 40 L 9 58 "
           "M 40 40 L 9 22"], "vaso jardim paisagismo", GREEN),
)

# =============================================================================== cozinha, banheiro e serviço
KITCHEN_BATH: tuple[PaletteEntry, ...] = (
    _rect("counter", "Bancada", COZ, (200, 60), f"fillColor=#F1F3F5;strokeColor={INK};", keywords="cozinha pia balcao"),
    _item("sink", "Pia de cozinha", COZ, (120, 60),
          ["r 0 0 120 60", "r 12 14 44 36", "l 30 28 8 8", "s M 34 4 L 34 20",
           "s M 68 16 L 112 16 M 68 26 L 112 26 M 68 36 L 112 36 M 68 46 L 112 46"], "cuba escorredor cozinha", WET),
    _item("stove", "Fogão 4 bocas", COZ, (60, 60),
          ["r 0 0 60 60", "l 7 7 18 18", "l 35 7 18 18", "l 7 31 18 18", "l 35 31 18 18", "s M 0 54 L 60 54"],
          "cooktop cozinha"),
    _item("fridge", "Geladeira", COZ, (70, 70),
          ["r 0 0 70 70", "s M 0 62 L 70 62 M 8 66 L 25 66", "t 35 32 14 center GEL"],
          "refrigerador cozinha"),
    _item("dishwasher", "Lava-louças", COZ, (60, 60), ["r 0 0 60 60", "s M 0 52 L 60 52", "t 30 27 14 center LL"],
          "maquina cozinha", WET),
    _item("toilet", "Vaso sanitário", COZ, (40, 68),
          ["r 0 0 40 20", "f M 6 20 L 34 20 C 42 42 36 68 20 68 C 4 68 -2 42 6 20 Z", "l 11 30 18 28"],
          "privada bacia banheiro", WET),
    _item("basin", "Lavatório", COZ, (60, 45), ["r 0 0 60 45", "e 10 10 40 29", "d 30 24 2", "s M 30 2 L 30 14"],
          "pia cuba banheiro", WET),
    _item("basin_double", "Lavatório duplo", COZ, (140, 50),
          ["r 0 0 140 50", "e 15 12 40 29", "e 85 12 40 29", "d 35 26 2", "d 105 26 2",
           "s M 35 3 L 35 16 M 105 3 L 105 16"],
          "pia cuba suite banheiro", WET),
    _item("shower", "Box com chuveiro", COZ, (90, 90),
          ["r 0 0 90 90", "s M 0 0 L 90 90 M 90 0 L 0 90", "e 35 35 20 20"], "ducha banheiro", WET),
    _item("bathtub", "Banheira", COZ, (170, 75),
          ["r 0 0 170 75", "f M 30 8 L 140 8 Q 162 8 162 37.5 Q 162 67 140 67 L 30 67 Q 8 67 8 37.5 Q 8 8 30 8 Z",
           "l 20 33 9 9"], "hidromassagem banheiro suite", WET),
    _item("laundry_sink", "Tanque", COZ, (60, 55),
          ["r 0 0 60 55", "r 6 12 48 37", "s M 12 20 L 48 20 M 12 27 L 48 27 M 12 34 L 48 34"],
          "lavanderia servico", WET),
    _item("washer", "Máquina de lavar", COZ, (60, 65),
          ["r 0 0 60 65", "s M 0 12 L 60 12", "l 10 18 40 40", "t 30 38 12 center ML"],
          "lavadora roupa lavanderia", WET),
    _item("water_heater", "Aquecedor", COZ, (45, 45),
          ["e 0 0 45 45", "t 22.5 22.5 14 center AQ"], "boiler gas agua", WET),
)

# =============================================================================== elétrica e hidráulica
INSTALLATIONS: tuple[PaletteEntry, ...] = (
    _item("light", "Ponto de luz (teto)", INS, (40, 40), ["e 0 0 40 40", "s M 6 6 L 34 34 M 34 6 L 6 34"],
          "eletrica lampada iluminacao", ELECTRIC, pins=CENTER),
    _item("light_wall", "Arandela", INS, (40, 30), ["s M 0 0 L 40 0", "e 8 2 24 24", "s M 20 0 L 20 26"],
          "eletrica lampada parede", ELECTRIC, pins=CENTER),
    _item("switch", "Interruptor", INS, (30, 30), ["e 0 0 30 30", "t 15 15 14 center S"], "eletrica simples",
          ELECTRIC, pins=CENTER),
    _item("switch3", "Interruptor paralelo", INS, (30, 30), ["e 0 0 30 30", "t 15 15 12 center S3"],
          "eletrica three-way", ELECTRIC, pins=CENTER),
    _item("outlet", "Tomada baixa", INS, (30, 30), ["f M 2 28 L 15 4 L 28 28 Z", "s M 15 4 L 15 0"],
          "eletrica 30 cm", ELECTRIC, pins=CENTER),
    _item("outlet_high", "Tomada média / alta", INS, (30, 30),
          [f"fill {RED}", "f M 2 28 L 15 4 L 28 28 Z", "s M 15 4 L 15 0"], "eletrica 130 cm 220 cm",
          ELECTRIC, pins=CENTER),
    _item("panel", "Quadro de distribuição", INS, (60, 20),
          ["r 0 0 60 20", f"fill {RED}", "f M 0 20 L 60 0 L 60 20 Z"], "eletrica QDC disjuntor", ELECTRIC,
          pins=CENTER),
    _item("data", "Ponto de rede / TV", INS, (30, 30), ["r 0 0 30 30", "t 15 15 12 center TV"],
          "internet dados antena", ELECTRIC, pins=CENTER),
    _item("ac", "Ar-condicionado (split)", INS, (90, 22), ["r 0 0 90 22", "s M 6 16 L 84 16", "t 45 8 10 center AC"],
          "climatizacao evaporadora", WET, pins=CENTER),
    _item("water_point", "Ponto de água", INS, (24, 24), ["e 0 0 24 24", "d 12 12 4"], "hidraulica torneira", WET,
          pins=CENTER),
    _item("drain", "Ralo", INS, (24, 24), ["r 0 0 24 24", "l 3 3 18 18", "s M 6 12 L 18 12 M 12 6 L 12 18"],
          "hidraulica esgoto", WET, pins=CENTER),
    _pipe("conduit", "Eletroduto", f"curved=1;dashed=1;strokeColor={RED};", "eletrica fio conduite"),
    _pipe("cold_water", "Tubulação de água fria", "edgeStyle=orthogonalEdgeStyle;strokeWidth=2;strokeColor=#019BCD;",
          "hidraulica cano"),
    _pipe("hot_water", "Tubulação de água quente", "edgeStyle=orthogonalEdgeStyle;strokeWidth=2;strokeColor=#E8590C;",
          "hidraulica cano"),
    _pipe("sewer", "Tubulação de esgoto",
          "edgeStyle=orthogonalEdgeStyle;strokeWidth=3;dashed=1;strokeColor=#6F4E37;", "hidraulica cano"),
)

# =============================================================================== cotas e símbolos
DIMENSIONS: tuple[PaletteEntry, ...] = (
    _item("dim_h", "Cota horizontal", COT, (300, 16),
          ["s M 0 8 L 300 8 M 0 0 L 0 16 M 300 0 L 300 16", "w 2", "s M -5 13 L 5 3 M 295 13 L 305 3"],
          "medida dimensao", value="3,00 m", style=ABOVE),
    _item("dim_v", "Cota vertical", COT, (16, 300),
          ["s M 8 0 L 8 300 M 0 0 L 16 0 M 0 300 L 16 300", "w 2", "s M 3 5 L 13 -5 M 3 305 L 13 295"],
          "medida dimensao", value="3,00 m",
          style="html=1;labelPosition=right;verticalLabelPosition=middle;align=left;verticalAlign=middle;spacingLeft=4;"),
    _item("north", "Norte", COT, (60, 75),
          ["t 30 7 16 center N", "e 0 15 60 60", f"fill {INK}", "f M 30 17 L 44 64 L 30 54 Z", "fill #FFFFFF",
           "f M 30 17 L 16 64 L 30 54 Z"], "orientacao bussola"),
    _item("scale", "Escala gráfica (5 m)", COT, (500, 24),
          ["t 0 6 12 left 0", "t 100 6 12 center 1", "t 200 6 12 center 2", "t 500 6 12 right 5 m",
           "r 0 14 500 8", f"fill {INK}", "r 0 14 100 8", "r 200 14 300 8"], "metros regua"),
    _item("level", "Cota de nível", COT, (30, 30),
          ["e 3 3 24 24", "s M 15 0 L 15 30 M 0 15 L 30 15", f"fill {INK}", "f M 15 15 L 15 3 C 21.6 3 27 8.4 27 15 Z",
           "f M 15 15 L 15 27 C 8.4 27 3 21.6 3 15 Z"], "piso altura", value="+0,10"),
    _item("entrance", "Acesso / entrada", COT, (40, 40), [f"fill {INK}", "f M 20 0 L 40 40 L 20 30 L 0 40 Z"],
          "seta entrada principal", value="Entrada"),
    _item("section", "Linha de corte", COT, (400, 30),
          ["dash", "s M 30 15 L 370 15", "solid", "e 0 0 30 30", "e 370 0 30 30", "t 15 15 14 center A",
           "t 385 15 14 center A"], "secao AA"),
    _rect("room_label", "Nome do ambiente", COT, (140, 50), "strokeColor=none;fillColor=none;fontSize=14;",
          "<b>Quarto</b><br>10,50 m²", "texto area rotulo", badge="Aa"),
)

# =============================================================================== registro
FLOORPLAN_CATEGORIES: tuple[PaletteCategory, ...] = (
    PaletteCategory(EST, "Planta Baixa – Paredes e Ambientes"),
    PaletteCategory(ABE, "Planta Baixa – Portas e Janelas"),
    PaletteCategory(MOV, "Planta Baixa – Móveis"),
    PaletteCategory(COZ, "Planta Baixa – Cozinha, Banheiro e Serviço"),
    PaletteCategory(INS, "Planta Baixa – Elétrica e Hidráulica"),
    PaletteCategory(COT, "Planta Baixa – Cotas e Símbolos"),
)
FLOORPLAN_ENTRIES: tuple[PaletteEntry, ...] = (
    *STRUCTURE, *OPENINGS, *FURNITURE_ITEMS, *KITCHEN_BATH, *INSTALLATIONS, *DIMENSIONS)
FLOORPLAN_DIAGRAMS: tuple[DiagramType, ...] = (
    DiagramType("floorplan", "Planta Baixa de Imóveis", "Arquitetura – Imóveis",
                (EST, ABE, MOV, COZ, INS, COT, "anotacoes"),
                "Paredes, portas, janelas, móveis, instalações e cotas. Escala: 1 unidade = 1 cm."),
)
