"""Pacotes de circuitos: eletrônicos, lógicos, microprocessadores, chips e quânticos.

Os símbolos são stencils embutidos (ver ``stencil.py``), com pinos fixos: ao ligar dois
componentes, o fio encosta no pino mais próximo do clique.
"""

from __future__ import annotations

from collections.abc import Sequence

from konektron.domain.catalog import ChildSpec, DiagramType, PaletteCategory, PaletteEntry
from konektron.domain.circuit_levels import CM, DS, INT, LEVEL_CATEGORIES, LEVEL_ENTRIES, LM, LP, UA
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
    block,
    box,
    frame,
    sym,
    two,
    wire,
)
from konektron.domain.stencil import PINS_FLAG, Pin, points_value

_E = PaletteEntry

# =============================================================================== eletrônica
PA, SO, SE = "ele_passivos", "ele_fontes", "ele_semi"
_ZIGZAG = "s M 10 20 L 13 12 L 20 28 L 27 12 L 34 28 L 41 12 L 47 28 L 50 20"
_COIL = "s M 10 20 C 10 9 20 9 20 20 C 20 9 30 9 30 20 C 30 9 40 9 40 20 C 40 9 50 9 50 20"
_LIGHT_OUT = ["s M 34 9 L 42 1 M 42 8 L 50 0", "k 42 1 39 2 41 4", "k 50 0 47 1 49 3"]
_LIGHT_IN = ["s M 20 1 L 27 8 M 12 0 L 19 7", "k 27 8 24 7 26 5", "k 19 7 16 6 18 4"]
_DIODE = "f M 22 11 L 22 29 L 38 20 Z"
_BJT_PINS: tuple[Pin, ...] = ((0, 0.5), (1, 0), (1, 1))
_BJT = ["s M 0 30 L 22 30 M 22 24 L 40 14 L 40 0 M 22 36 L 40 46 L 40 60",
        "w 3", "s M 22 17 L 22 43", "w 1"]
_FET = ["s M 0 30 L 18 30 M 18 16 L 18 44", "w 2", "s M 24 13 L 24 21 M 24 26 L 24 34 M 24 39 L 24 47", "w 1",
        "s M 24 17 L 40 17 L 40 0 M 24 43 L 40 43 L 40 60 M 24 30 L 40 30 L 40 43"]
_MOS_PINS: tuple[Pin, ...] = ((0, 0.5), (1, 0), (1, 1))
_CIRCLE = "e 10 0 40 40"
_SRC_GAP = (10, 50)



def _bridge_diode(x: float, y: float, dy: int) -> list[str]:
    """Diodo na diagonal, conduzindo para a direita (``dy``: -1 sobe, 1 desce)."""
    k = 0.7071
    def at(along: float, across: float) -> str:
        return f"{x + k * (along - across * dy):.4g} {y + k * (along * dy + across):.4g}"
    return [f"k {at(-5, -5)} {at(-5, 5)} {at(4, 0)}", f"s M {at(6, -6)} L {at(6, 6)}"]


ELECTRONIC: tuple[PaletteEntry, ...] = (
    two("ele.resistor", "Resistor", PA, [_ZIGZAG], "R1", "resistor resistencia ohm", (10, 50)),
    two("ele.resistor_iec", "Resistor (IEC)", PA, ["r 10 13 40 14"], "R1", "resistor iec", (10, 50)),
    sym("ele.potentiometer", "Potenciômetro", PA, (60, 40),
         ["s M 0 20 L 10 20 M 50 20 L 60 20", _ZIGZAG, "s M 30 0 L 30 10", "k 27 8 33 8 30 14"],
         [*SIDES, (0.5, 0)], "RV1", "potenciometro trimpot variavel"),
    two("ele.thermistor", "Termistor (NTC/PTC)", PA, ["r 10 13 40 14", "s M 12 34 L 18 34 L 44 6"], "NTC",
         "termistor ntc ptc temperatura", (10, 50)),
    two("ele.ldr", "LDR (fotorresistor)", PA, ["r 10 13 40 14", *_LIGHT_IN], "LDR", "ldr luz sensor", (10, 50)),
    two("ele.capacitor", "Capacitor", PA, ["w 2", "s M 27 8 L 27 32 M 33 8 L 33 32"], "C1", "capacitor farad",
         (27, 33)),
    two("ele.capacitor_pol", "Capacitor polarizado", PA,
         ["w 2", "s M 27 8 L 27 32 M 37 8 Q 29 20 37 32", "w 1", "s M 17 8 L 17 14 M 14 11 L 20 11"], "C1",
         "eletrolitico polarizado", (27, 33)),
    two("ele.capacitor_var", "Capacitor variável", PA,
         ["w 2", "s M 27 8 L 27 32 M 33 8 L 33 32", "w 1", "s M 16 34 L 42 8", "k 44 6 39 8 42 11"], "CV",
         "varicap trimmer", (27, 33)),
    two("ele.inductor", "Indutor", PA, [_COIL], "L1", "indutor bobina henry", (10, 50)),
    two("ele.inductor_core", "Indutor com núcleo", PA, [_COIL, "s M 10 8 L 50 8 M 10 5 L 50 5"], "L1",
         "indutor ferrite nucleo", (10, 50)),
    sym("ele.transformer", "Transformador", PA, (80, 80),
         ["s M 0 20 L 25 20 C 36 20 36 30 25 30 C 36 30 36 40 25 40 C 36 40 36 50 25 50 C 36 50 36 60 25 60 L 0 60",
          "s M 80 20 L 55 20 C 44 20 44 30 55 30 C 44 30 44 40 55 40 C 44 40 44 50 55 50 C 44 50 44 60 55 60 L 80 60",
          "s M 38 18 L 38 62 M 42 18 L 42 62"],
         [(0, 0.25), (0, 0.75), (1, 0.25), (1, 0.75)], "T1", "transformador trafo"),
    two("ele.fuse", "Fusível", PA, ["r 10 13 40 14", "s M 10 20 L 50 20"], "F1", "fusivel protecao", (10, 50)),
    two("ele.crystal", "Cristal oscilador", PA, ["r 26 9 8 22", "w 2", "s M 22 10 L 22 30 M 38 10 L 38 30"], "Y1",
         "cristal quartzo oscilador", (22, 38)),
    two("ele.switch", "Chave (SPST)", PA, ["s M 17 19 L 42 6", "e 13 17 6 6", "e 41 17 6 6"], "S1",
         "chave interruptor switch", (13, 47)),
    two("ele.button", "Botão (push-button)", PA,
         ["e 13 17 6 6", "e 41 17 6 6", "s M 14 12 L 46 12 M 30 12 L 30 3 M 24 3 L 36 3"], "SW1", "botao push",
         (13, 47)),
    sym("ele.spdt", "Chave (SPDT)", PA, (60, 40),
         ["s M 0 20 L 13 20 M 47 10 L 60 10 M 47 30 L 60 30 M 18 18 L 42 11", "e 13 17 6 6", "e 41 7 6 6",
          "e 41 27 6 6"], [(0, 0.5), (1, 0.25), (1, 0.75)], "S1", "chave spdt reversora"),
    sym("ele.relay", "Relé", PA, (80, 60),
         ["r 10 30 20 20", "s M 0 40 L 10 40 M 30 40 L 40 40 L 40 60 M 10 50 L 30 30",
          "s M 40 20 L 48 20 M 72 10 L 80 10 M 72 30 L 80 30 M 53 18 L 67 11 M 40 20 L 40 0", "e 47 17 6 6",
          "e 66 7 6 6", "e 66 27 6 6", "dash", "s M 20 30 L 20 14 L 58 14", "solid"],
         [(0, 2 / 3), (0.5, 1), (0.5, 0), (1, 1 / 6), (1, 0.5)], "K1", "rele contator"),
    two("ele.lamp", "Lâmpada", PA, [_CIRCLE, "s M 16 6 L 44 34 M 44 6 L 16 34"], "LP1", "lampada", _SRC_GAP),
    two("ele.motor", "Motor", PA, [_CIRCLE, "t 30 20 18 center M"], "M1", "motor dc", _SRC_GAP),
    sym("ele.speaker", "Alto-falante", PA, (60, 60),
         ["s M 0 20 L 20 20 M 0 40 L 20 40", "r 20 15 12 30", "f M 32 15 L 50 2 L 50 58 L 32 45 Z"],
         [(0, 1 / 3), (0, 2 / 3)], "LS1", "alto falante audio"),
    sym("ele.antenna", "Antena", PA, (40, 40), ["s M 20 40 L 20 0 M 4 0 L 20 18 L 36 0"], [(0.5, 1)], "ANT",
         "antena rf"),
    # fontes, referências e medição
    two("ele.vdc", "Fonte de tensão CC", SO, [_CIRCLE, "s M 16 20 L 24 20 M 20 16 L 20 24 M 36 20 L 44 20"], "V1",
         "fonte tensao dc cc", _SRC_GAP),
    two("ele.vac", "Fonte de tensão CA", SO, [_CIRCLE, "s M 18 20 C 22 6 27 6 30 20 C 33 34 38 34 42 20"], "V1",
         "fonte ac ca senoidal", _SRC_GAP),
    two("ele.vpulse", "Fonte de pulso", SO, [_CIRCLE, "s M 17 26 L 24 26 L 24 13 L 35 13 L 35 26 L 43 26"], "V1",
         "pulso gerador quadrada", _SRC_GAP),
    two("ele.idc", "Fonte de corrente", SO, [_CIRCLE, "s M 17 20 L 36 20", "k 36 15 36 25 43 20"], "I1",
         "fonte corrente", _SRC_GAP),
    two("ele.vdep", "Fonte dependente", SO, ["f M 10 20 L 30 0 L 50 20 L 30 40 Z",
                                             "s M 17 20 L 25 20 M 21 16 L 21 24 M 35 20 L 43 20"], "E1",
         "fonte controlada dependente", _SRC_GAP),
    two("ele.cell", "Célula", SO, ["s M 27 6 L 27 34", "w 3", "s M 33 13 L 33 27", "w 1"], "BT1", "pilha celula",
         (27, 33)),
    two("ele.battery", "Bateria", SO,
         ["s M 20 6 L 20 34 M 34 6 L 34 34", "w 3", "s M 26 13 L 26 27 M 40 13 L 40 27", "w 1",
          "s M 26 20 L 34 20"], "BT1", "bateria", (20, 40)),
    sym("ele.ground", "Terra (GND)", SO, (40, 30), ["s M 20 0 L 20 14 M 4 14 L 36 14 M 10 20 L 30 20 M 16 26 L 24 26"],
         [(0.5, 0)], "", "terra gnd ground massa"),
    sym("ele.chassis", "Terra de chassi", SO, (40, 30),
         ["s M 20 0 L 20 14 M 4 14 L 36 14 M 8 14 L 2 26 M 20 14 L 14 26 M 32 14 L 26 26"], [(0.5, 0)], "",
         "chassi carcaca"),
    sym("ele.agnd", "Terra analógico", SO, (40, 30), ["s M 20 0 L 20 12", "f M 6 12 L 34 12 L 20 28 Z"], [(0.5, 0)],
         "", "terra analogico agnd sinal"),
    sym("ele.vcc", "Alimentação (VCC)", SO, (40, 30), ["s M 20 30 L 20 8 M 12 16 L 20 6 L 28 16"], [(0.5, 1)],
         "VCC", "vcc vdd alimentacao", "html=1;verticalLabelPosition=top;verticalAlign=bottom;align=center;"),
    two("ele.voltmeter", "Voltímetro", SO, [_CIRCLE, "t 30 20 18 center V"], "", "voltimetro medidor", _SRC_GAP),
    two("ele.ammeter", "Amperímetro", SO, [_CIRCLE, "t 30 20 18 center A"], "", "amperimetro medidor", _SRC_GAP),
    two("ele.ohmmeter", "Ohmímetro", SO, [_CIRCLE, "t 30 20 18 center Ω"], "", "ohmimetro medidor", _SRC_GAP),
    sym("ele.scope", "Osciloscópio", SO, (60, 60),
         ["e 10 0 40 40", "s M 16 20 L 22 20 L 26 10 L 32 30 L 36 20 L 44 20 M 20 37 L 20 60 M 40 37 L 40 60"],
         [(1 / 3, 1), (2 / 3, 1)], "XSC1", "osciloscopio medidor"),
    sym("ele.testpoint", "Ponto de teste", SO, (20, 30), ["e 5 0 10 10", "s M 10 10 L 10 30"], [(0.5, 1)], "TP1",
         "ponto teste", "html=1;verticalLabelPosition=top;verticalAlign=bottom;align=center;"),
    # semicondutores e CIs
    two("ele.diode", "Diodo", SE, [_DIODE, "s M 38 11 L 38 29"], "D1", "diodo retificador", (22, 38)),
    two("ele.zener", "Diodo Zener", SE, [_DIODE, "s M 42 8 L 38 11 L 38 29 L 34 32"], "DZ1", "zener", (22, 38)),
    two("ele.schottky", "Diodo Schottky", SE, [_DIODE, "s M 43 15 L 43 11 L 38 11 L 38 29 L 33 29 L 33 25"], "D1",
         "schottky", (22, 38)),
    two("ele.led", "LED", SE, [_DIODE, "s M 38 11 L 38 29", *_LIGHT_OUT], "LED1", "led emissor luz", (22, 38)),
    two("ele.photodiode", "Fotodiodo", SE, [_DIODE, "s M 38 11 L 38 29", *_LIGHT_IN], "PD1", "fotodiodo", (22, 38)),
    sym("ele.bridge", "Ponte retificadora", SE, (80, 80),
         ["f M 40 5 L 75 40 L 40 75 L 5 40 Z", "s M 0 40 L 5 40 M 75 40 L 80 40 M 40 0 L 40 5 M 40 75 L 40 80",
          *(op for x, y,
          dy in ((22, 23, -1), (58, 23, 1), (22, 57, 1), (58, 57, -1)) for op in _bridge_diode(x, y, dy)),
          "t 40 14 9 center ~", "t 40 66 9 center ~",
          "t 14 40 10 center −", "t 66 40 10 center +"],
         [(0, 0.5), (1, 0.5), (0.5, 0), (0.5, 1)], "BR1", "ponte retificador diodos"),
    sym("ele.npn", "Transistor NPN", SE, (40, 60), [*_BJT, "k 38 45 31 45 34 39"], _BJT_PINS, "Q1",
         "transistor bjt npn bipolar"),
    sym("ele.pnp", "Transistor PNP", SE, (40, 60), [*_BJT, "k 25 38 32 38 29 44"], _BJT_PINS, "Q1",
         "transistor bjt pnp bipolar"),
    sym("ele.nmos", "MOSFET canal N", SE, (40, 60), [*_FET, "k 25 30 32 26 32 34"], _MOS_PINS, "M1",
         "mosfet nmos fet"),
    sym("ele.pmos", "MOSFET canal P", SE, (40, 60), [*_FET, "k 38 30 31 26 31 34"], _MOS_PINS, "M1",
         "mosfet pmos fet"),
    sym("ele.njfet", "JFET canal N", SE, (40, 60),
         ["s M 0 30 L 22 30 M 22 20 L 40 20 L 40 0 M 22 40 L 40 40 L 40 60", "w 3", "s M 22 14 L 22 46", "w 1",
          "k 20 30 13 26 13 34"], _MOS_PINS, "J1", "jfet fet"),
    sym("ele.igbt", "IGBT", SE, (40, 60),
         ["s M 0 30 L 17 30 M 17 18 L 17 42 M 22 24 L 40 14 L 40 0 M 22 36 L 40 46 L 40 60", "w 3",
          "s M 22 15 L 22 45", "w 1", "k 38 45 31 45 34 39"], _MOS_PINS, "Q1", "igbt potencia"),
    sym("ele.scr", "Tiristor (SCR)", SE, (60, 40),
         ["s M 0 20 L 22 20 M 38 20 L 60 20", _DIODE, "s M 38 11 L 38 29 M 38 22 L 50 34 L 50 40"],
         [*SIDES, (5 / 6, 1)], "SCR1", "tiristor scr"),
    sym("ele.triac", "TRIAC", SE, (60, 40),
         ["s M 0 20 L 22 20 M 38 20 L 60 20", "f M 22 20 L 22 2 L 38 11 Z", "f M 38 20 L 38 38 L 22 29 Z",
          "s M 22 2 L 22 38 M 38 2 L 38 38 M 38 26 L 50 34 L 50 40"], [*SIDES, (5 / 6, 1)], "TR1", "triac"),
    sym("ele.opamp", "Amplificador operacional", SE, (80, 80),
         ["f M 15 5 L 15 75 L 65 40 Z",
         "s M 0 20 L 15 20 M 0 60 L 15 60 M 65 40 L 80 40 M 40 0 L 40 22 M 40 58 L 40 80",
          "s M 19 20 L 27 20 M 19 60 L 27 60 M 23 56 L 23 64"],
         [(0, 0.25), (0, 0.75), (1, 0.5), (0.5, 0), (0.5, 1)], "U1", "ampop opamp amplificador operacional"),
    sym("ele.comparator", "Comparador", SE, (80, 80),
         ["f M 15 5 L 15 75 L 65 40 Z", "s M 0 20 L 15 20 M 0 60 L 15 60 M 65 40 L 80 40",
          "s M 19 20 L 27 20 M 23 16 L 23 24 M 19 60 L 27 60 M 32 45 L 38 45 L 38 35 L 44 35"],
         [(0, 0.25), (0, 0.75), (1, 0.5)], "U1", "comparador"),
    sym("ele.optocoupler", "Optoacoplador", SE, (80, 60),
         ["r 10 0 60 60", "s M 0 10 L 22 10 L 22 22 M 22 34 L 22 50 L 0 50 M 15 34 L 29 34",
         "f M 15 22 L 29 22 L 22 34 Z",
          "s M 34 26 L 42 26 M 34 32 L 42 32", "k 43 26 40 24 40 28", "k 43 32 40 30 40 34",
          "s M 50 26 L 60 18 L 60 10 L 80 10 M 50 34 L 60 42 L 60 50 L 80 50", "w 3", "s M 50 20 L 50 40", "w 1",
          "k 59 41 54 41 57 37"],
         [(0, 1 / 6), (0, 5 / 6), (1, 1 / 6), (1, 5 / 6)], "OK1", "optoacoplador isolador"),
    block("ele.regulator", "Regulador de tensão", SE, ["IN"], ["OUT"], "7805", bottom=["GND"], width=120,
           keywords="regulador 7805 ldo", badge="REG", color="spacingBottom=18;"),
    block("ele.timer555", "Temporizador 555", SE, ["~TRIG", "THR", "DIS", "~RST"], ["OUT", "CV"], "555",
           bottom=["GND"], top=["VCC"], width=140, keywords="555 timer astavel", badge="555"),
    block("ele.ic", "CI genérico (8 pinos)", SE, ["1", "2", "3", "4"], ["8", "7", "6", "5"], "U1", width=120,
           keywords="circuito integrado ci generico", badge="CI"),
)

# =============================================================================== ligações (compartilhadas)
LI = "circ_ligacoes"
WIRES: tuple[PaletteEntry, ...] = (
    wire("wire.wire", "Fio", LI, keywords="fio condutor trilha"),
    wire("wire.signal", "Sinal (com direção)", LI, "endArrow=block;endFill=1;endSize=6;", keywords="sinal seta"),
    wire("wire.clock", "Sinal de clock", LI, "endArrow=block;endSize=6;strokeColor=#7C3AED;dashed=1;", "CLK",
          "clock relogio"),
    wire("wire.bus", "Barramento", LI, "strokeWidth=4;strokeColor=#019BCD;", "[31:0]", "barramento bus"),
    wire("wire.data_bus", "Barramento de dados", LI,
          "strokeWidth=4;strokeColor=#019BCD;startArrow=block;endArrow=block;startSize=4;endSize=4;", "D[7:0]",
          "barramento dados data bus"),
    wire("wire.address_bus", "Barramento de endereços", LI,
          "strokeWidth=4;strokeColor=#FE7D05;endArrow=block;endSize=4;", "A[15:0]", "barramento enderecos address"),
    wire("wire.control_bus", "Barramento de controle", LI,
          "strokeWidth=2;strokeColor=#007A4F;dashed=1;endArrow=block;endSize=6;", "RD/WR", "barramento controle"),
    wire("wire.irq", "Interrupção", LI, "strokeColor=#DC3545;endArrow=block;endSize=6;", "IRQ", "interrupcao irq"),
    wire("wire.power", "Linha de alimentação", LI, "strokeColor=#DC3545;strokeWidth=2;", "VDD", "alimentacao vdd"),
    wire("wire.diff", "Par diferencial", LI, "shape=link;width=4;", "", "diferencial lvds par"),
    sym("wire.junction", "Nó de conexão", LI, (10, 10), ["d 5 5 4"], [(0.5, 0.5)], "", "no juncao conexao"),
    sym("wire.nc", "Não conectado", LI, (10, 10), ["s M 0 0 L 10 10 M 10 0 L 0 10"], [(0.5, 0.5)], "",
         "nc nao conectado"),
    _E("wire.netlabel", "Rótulo de rede", LI, "vertex",
       f"text;{INSIDE}{PINS_FLAG}=1;points={points_value([*SIDES, (0.5, 1)])};", "NET1", 60, 20,
       keywords="rotulo rede net label"),
)

# =============================================================================== circuitos lógicos
LG, LB = "log_portas", "log_blocos"
_IN2: tuple[Pin, ...] = ((0, 0.25), (0, 0.75), (1, 0.5))
_IN3: tuple[Pin, ...] = ((0, 0.25), (0, 0.5), (0, 0.75), (1, 0.5))
_AND = "f M 15 0 L 40 0 C 51 0 60 9 60 20 C 60 31 51 40 40 40 L 15 40 Z"
_OR = "f M 13 0 L 24 0 Q 47 1 60 20 Q 47 39 24 40 L 13 40 Q 23 20 13 0 Z"
_XOR_ARC = "s M 7 0 Q 17 20 7 40"
_BUF = "f M 18 2 L 18 38 L 56 20 Z"
_DOT = "e 60 16 8 8"


def _gate(key: str, title: str, body: Sequence[str], inverted: bool, inputs: int = 2, lead: int = 17,
          keywords: str = "", tip: int = 60) -> PaletteEntry:
    ys = {1: (20,), 2: (10, 30), 3: (10, 20, 30)}[inputs]
    out = 68 if inverted else tip
    lines = " ".join(f"M 0 {y} L {lead} {y}" for y in ys) + f" M {out} 20 L 80 20"
    pins = {1: SIDES, 2: _IN2, 3: _IN3}[inputs]
    return sym(key, title, LG, (80, 40), [f"s {lines}", *body, *([_DOT] if inverted else [])], pins, "",
                f"porta logica {keywords}")


_7SEG = ["r 10 0 40 80", "w 4", "s M 20 14 L 40 14 M 40 16 L 40 38 M 40 42 L 40 64 M 20 66 L 40 66 "
         "M 20 42 L 20 64 M 20 16 L 20 38 M 20 40 L 40 40", "w 1", "d 45 68 2",
         "s " + " ".join(f"M 0 {10 * i} L 10 {10 * i}" for i in range(1, 8))]

LOGIC: tuple[PaletteEntry, ...] = (
    _gate("log.buffer", "Buffer", [_BUF], False, 1, 18, "buffer", 56),
    _gate("log.not", "NOT (inversor)", ["f M 18 2 L 18 38 L 60 20 Z"], True, 1, 18, "not inversor"),
    _gate("log.and", "AND (E)", [_AND], False, 2, 15, "and e"),
    _gate("log.nand", "NAND", [_AND], True, 2, 15, "nand"),
    _gate("log.or", "OR (OU)", [_OR], False, 2, 17, "or ou"),
    _gate("log.nor", "NOR", [_OR], True, 2, 17, "nor"),
    _gate("log.xor", "XOR (OU exclusivo)", [_OR, _XOR_ARC], False, 2, 11, "xor exclusivo"),
    _gate("log.xnor", "XNOR", [_OR, _XOR_ARC], True, 2, 11, "xnor coincidencia"),
    _gate("log.and3", "AND de 3 entradas", [_AND], False, 3, 15, "and3"),
    _gate("log.nand3", "NAND de 3 entradas", [_AND], True, 3, 15, "nand3"),
    _gate("log.or3", "OR de 3 entradas", [_OR], False, 3, 17, "or3"),
    _gate("log.nor3", "NOR de 3 entradas", [_OR], True, 3, 17, "nor3"),
    sym("log.tristate", "Buffer tri-state", LG, (80, 40),
         ["s M 0 20 L 18 20 M 56 20 L 80 20 M 40 40 L 40 28", _BUF], [*SIDES, (0.5, 1)], "", "tristate 3 estados"),
    sym("log.schmitt", "Inversor Schmitt", LG, (80, 40),
         ["s M 0 20 L 18 20 M 68 20 L 80 20", "f M 18 2 L 18 38 L 60 20 Z", _DOT,
          "s M 23 25 L 31 25 L 31 15 L 39 15 M 27 25 L 27 15 L 31 15"], SIDES, "", "schmitt histerese"),
    sym("log.input", "Entrada lógica", LG, (60, 20), ["f M 0 0 L 40 0 L 50 10 L 40 20 L 0 20 Z", "s M 50 10 L 60 10"],
         [(1, 0.5)], "A", "entrada input", "html=1;align=center;verticalAlign=middle;spacingRight=14;"),
    sym("log.output", "Saída lógica", LG, (60, 20), ["s M 0 10 L 10 10", "f M 10 0 L 50 0 L 60 10 L 50 20 L 10 20 Z"],
         [(0, 0.5)], "S", "saida output", "html=1;align=center;verticalAlign=middle;spacingLeft=6;"),
    sym("log.high", "Nível alto (1)", LG, (40, 20), ["r 0 0 24 20", "s M 24 10 L 40 10", "t 12 10 12 center 1"],
         [(1, 0.5)], "", "constante um alto"),
    sym("log.low", "Nível baixo (0)", LG, (40, 20), ["r 0 0 24 20", "s M 24 10 L 40 10", "t 12 10 12 center 0"],
         [(1, 0.5)], "", "constante zero baixo"),
    sym("log.clock", "Clock", LG, (60, 40),
         ["r 0 0 44 40", "s M 44 20 L 60 20 M 7 28 L 14 28 L 14 12 L 23 12 L 23 28 L 32 28 L 32 12 L 38 12"],
         [(1, 0.5)], "CLK", "clock relogio oscilador"),
    # blocos combinacionais e sequenciais
    block("log.sr", "Latch SR", LB, ["S", "R"], ["Q", "~Q"], "SR", keywords="latch sr", badge="SR"),
    block("log.dlatch", "Latch D", LB, ["D", "EN"], ["Q", "~Q"], "", keywords="latch d", badge="LD"),
    block("log.dff", "Flip-flop D", LB, ["D", ">CLK"], ["Q", "~Q"], "", keywords="flip flop d", badge="D"),
    block("log.dff_sr", "Flip-flop D com set/reset", LB, ["D", ">CLK"], ["Q", "~Q"], "", bottom=["CLR"],
           top=["PRE"], keywords="flip flop preset clear", badge="D"),
    block("log.jkff", "Flip-flop JK", LB, ["J", ">CLK", "K"], ["Q", "~Q"], "", keywords="flip flop jk", badge="JK"),
    block("log.tff", "Flip-flop T", LB, ["T", ">CLK"], ["Q", "~Q"], "", keywords="flip flop t", badge="T"),
    sym("log.mux2", "Multiplexador 2:1", LB, (60, 80),
         ["f M 15 0 L 45 15 L 45 65 L 15 80 Z", "s M 0 20 L 15 20 M 0 60 L 15 60 M 45 40 L 60 40 M 30 72.5 L 30 80",
          "t 19 20 9 left 0", "t 19 60 9 left 1"], [(0, 0.25), (0, 0.75), (1, 0.5), (0.5, 1)], "", "mux multiplexador"),
    sym("log.mux4", "Multiplexador 4:1", LB, (60, 120),
         ["f M 15 0 L 45 20 L 45 100 L 15 120 Z",
          "s M 0 30 L 15 30 M 0 50 L 15 50 M 0 70 L 15 70 M 0 90 L 15 90 M 45 60 L 60 60 "
          "M 20 116.7 L 20 120 M 40 103.3 L 40 120",
          "t 19 30 9 left 00", "t 19 50 9 left 01", "t 19 70 9 left 10", "t 19 90 9 left 11"],
         [(0, .25), (0, 5 / 12), (0, 7 / 12), (0, .75), (1, .5), (1 / 3, 1), (2 / 3, 1)], "", "mux multiplexador 4"),
    sym("log.demux", "Demultiplexador 1:2", LB, (60, 80),
         ["f M 45 0 L 15 15 L 15 65 L 45 80 Z", "s M 0 40 L 15 40 M 45 20 L 60 20 M 45 60 L 60 60 M 30 72.5 L 30 80",
          "t 41 20 9 right 0", "t 41 60 9 right 1"], [(0, .5), (1, .25), (1, .75), (.5, 1)], "", "demux"),
    block("log.decoder", "Decodificador 2:4", LB, ["A0", "A1", "EN"], ["Y0", "Y1", "Y2", "Y3"], "DEC",
           keywords="decoder decodificador", badge="DEC"),
    block("log.encoder", "Codificador 4:2", LB, ["I0", "I1", "I2", "I3"], ["Y0", "Y1"], "ENC",
           keywords="encoder codificador", badge="ENC"),
    block("log.half_adder", "Meio somador", LB, ["A", "B"], ["S", "C"], "HA", keywords="half adder soma", badge="HA"),
    block("log.full_adder", "Somador completo", LB, ["A", "B", "Cin"], ["S", "Cout"], "Σ",
           keywords="full adder soma", badge="Σ"),
    block("log.comparator", "Comparador de magnitude", LB, ["A", "B"], ["A>B", "A=B", "A<B"], "",
           keywords="comparador magnitude", badge="CMP"),
    block("log.register", "Registrador paralelo", LB, ["D[7:0]", "EN", ">CLK"], ["Q[7:0]"], "REG", width=160,
           keywords="registrador", badge="REG"),
    block("log.shift", "Registrador de deslocamento", LB, ["SI", "EN", ">CLK"], ["Q[7:0]", "SO"], "SHR", width=160,
           keywords="shift deslocamento", badge="SHR"),
    block("log.counter", "Contador", LB, ["EN", "~RST", ">CLK"], ["Q[3:0]", "TC"], "CTR", width=160,
           keywords="contador counter", badge="CTR"),
    block("log.ram", "Memória RAM", LB, ["A[7:0]", "DI[7:0]", "WE", ">CLK"], ["DO[7:0]"], "RAM", width=180,
           keywords="memoria ram", badge="RAM"),
    block("log.rom", "Memória ROM", LB, ["A[7:0]", "EN"], ["D[7:0]"], "ROM", width=160, keywords="memoria rom",
           badge="ROM"),
    block("log.fsm", "Máquina de estados (FSM)", LB, ["IN", "~RST", ">CLK"], ["OUT", "ST"], "FSM",
           keywords="fsm estados sequencial", badge="FSM"),
    sym("log.seven", "Display de 7 segmentos", LB, (60, 80), _7SEG, [(0, i / 8) for i in range(1, 8)], "",
         "display sete segmentos"),
)

# =============================================================================== microprocessadores
MC, MI = "mic_ci", "mic_interno"


def _dip(key: str, title: str, pins: int, value: str, keywords: str) -> PaletteEntry:
    """Encapsulamento DIP visto de cima, com numeração dos pinos."""
    side = pins // 2
    height, width = 20 * side + 10, 120
    ops = [f"r 15 0 90 {height}", "s M 52 0 C 52 10 68 10 68 0"]
    left: list[Pin] = []
    right: list[Pin] = []
    for i in range(side):
        y = 15 + 20 * i
        ops += [f"r 0 {y - 4} 15 8", f"r 105 {y - 4} 15 8", f"t 19 {y} 8 left {i + 1}",
                f"t 101 {y} 8 right {pins - i}"]
        left.append((0, y / height))
        right.append((1, y / height))
    return sym(key, title, MC, (width, height), ops, [*left, *reversed(right)], value, keywords,
                "html=1;align=center;verticalAlign=middle;fontStyle=1;", f"DIP{pins}")


def _qfp(key: str, title: str, per_side: int, value: str, keywords: str) -> PaletteEntry:
    """Encapsulamento QFP: pinos nos quatro lados, em sentido anti-horário a partir do ponto 1."""
    size = 20 * per_side + 40
    ops = [f"r 15 15 {size - 30} {size - 30}", "l 22 22 8 8"]
    offsets = [30 + 20 * i for i in range(per_side)]
    sides: list[list[Pin]] = [[], [], [], []]
    for i, c in enumerate(offsets):
        ops += [f"r 0 {c - 4} 15 8", f"r {size - 15} {c - 4} 15 8", f"r {c - 4} 0 8 15",
                f"r {c - 4} {size - 15} 8 15"]
        if i in (0, per_side - 1):
            ops += [f"t 19 {c + (8 if i == 0 else 0)} 8 left {i + 1}",
                    f"t {size - 19} {c} 8 right {3 * per_side - i}"]
        sides[0].append((0, c / size))
        sides[1].append((c / size, 1))
        sides[2].insert(0, (1, c / size))
        sides[3].insert(0, (c / size, 0))
    return sym(key, title, MC, (size, size), ops, [p for s in sides for p in s], value, keywords,
                "html=1;align=center;verticalAlign=middle;fontStyle=1;", "QFP")


def _bga(key: str, title: str, n: int, value: str, keywords: str) -> PaletteEntry:
    size = 20 * n + 20
    centers = [20 + 20 * i for i in range(n)]
    ops = [f"r 0 0 {size} {size}", "s M 0 10 L 10 0",
           *(f"e {x - 5} {y - 5} 10 10" for y in centers for x in centers)]
    pins = [(x / size, y / size) for y in centers for x in centers]
    return sym(key, title, MC, (size, size), ops, pins, value, keywords, BELOW, "BGA")


_REGISTER_ROW = ("text;strokeColor=none;fillColor=none;align=center;verticalAlign=middle;overflow=hidden;rotatable=0;"
                 "points=[[0,0.5],[1,0.5]];portConstraint=eastwest;whiteSpace=wrap;html=1;")
_ALU = ["f M 0 0 L 45 0 L 60 20 L 75 0 L 120 0 L 90 60 L 30 60 Z"]
_CELLS = ["r 0 0 160 40", "s " + " ".join(f"M {20 * i} 14 L {20 * i} 40" for i in range(1, 8)) + " M 0 14 L 160 14",
          *(f"t {20 * i + 10} 7 8 center {7 - i}" for i in range(8))]
_CELL_PINS = [((20 * i + 10) / 160, y) for y in (0, 1) for i in range(8)]
_BUS_H = "f M 0 20 L 20 0 L 20 10 L 380 10 L 380 0 L 400 20 L 380 40 L 380 30 L 20 30 L 20 40 Z"
_BUS_V = "f M 20 0 L 40 20 L 30 20 L 30 280 L 40 280 L 20 300 L 0 280 L 10 280 L 10 20 L 0 20 Z"

MICRO: tuple[PaletteEntry, ...] = (
    block("mic.cpu8", "Microprocessador de 8 bits", MC,
           [">CLK", "~RESET", "~INT", "~NMI", "~WAIT", "~BUSRQ", "VCC", "GND"],
           ["A[15:0]", "D[7:0]", "~MREQ", "~IORQ", "~RD", "~WR", "~HALT", "~BUSAK"], "CPU 8 bits", width=220,
           keywords="microprocessador cpu 8 bits z80 8085", badge="µP8", color=BLUE),
    block("mic.cpu16", "Microprocessador de 16 bits", MC,
           [">CLK", "~RESET", "INTR", "NMI", "READY", "HOLD", "VCC", "GND"],
           ["AD[15:0]", "A[19:16]", "ALE", "~RD", "~WR", "M/IO", "~DEN", "HLDA"], "CPU 16 bits", width=220,
           keywords="microprocessador cpu 16 bits 8086", badge="µP16", color=BLUE),
    block("mic.cpu32", "Microprocessador de 32 bits", MC,
           [">CLK", "~RESET", "IRQ", "FIQ", "READY", "JTAG", "VDD", "VSS"],
           ["HADDR[31:0]", "HWDATA[31:0]", "HRDATA[31:0]", "HWRITE", "HTRANS", "HSIZE", "HRESP", "SLEEP"],
           "CPU 32 bits", width=260, keywords="microprocessador cpu 32 bits risc arm riscv", badge="µP32", color=BLUE),
    block("mic.mcu", "Microcontrolador", MC, [">XTAL", "~RESET", "PA[7:0]", "PB[7:0]", "VCC", "GND"],
           ["TX", "RX", "SDA", "SCL", "PWM", "ADC"], "MCU", width=180, keywords="microcontrolador mcu avr pic arduino",
           badge="MCU", color=GREEN),
    _dip("mic.dip8", "Encapsulamento DIP-8", 8, "U1", "dip dip8 encapsulamento"),
    _dip("mic.dip14", "Encapsulamento DIP-14", 14, "U1", "dip dip14 encapsulamento"),
    _dip("mic.dip16", "Encapsulamento DIP-16", 16, "U1", "dip dip16 encapsulamento"),
    _dip("mic.dip28", "Encapsulamento DIP-28", 28, "U1", "dip dip28 encapsulamento"),
    _dip("mic.dip40", "Microprocessador DIP-40", 40, "CPU", "dip dip40 microprocessador"),
    _qfp("mic.qfp32", "Encapsulamento QFP-32", 8, "CPU", "qfp tqfp encapsulamento"),
    _qfp("mic.qfp64", "Encapsulamento QFP-64", 16, "CPU", "qfp lqfp encapsulamento"),
    _bga("mic.bga64", "Encapsulamento BGA-64", 8, "CPU", "bga esferas encapsulamento"),
    block("mic.ram", "Memória RAM externa", MC, ["A[15:0]", "~CS", "~OE", "~WE"], ["D[7:0]"], "RAM", width=200,
           keywords="ram sram externa", badge="RAM", color=ORANGE),
    block("mic.rom", "Memória ROM/EPROM", MC, ["A[15:0]", "~CS", "~OE"], ["D[7:0]"], "ROM", width=200,
           keywords="rom eprom flash", badge="ROM", color=ORANGE),
    block("mic.pio", "Porta de E/S paralela (PIO)", MC, ["D[7:0]", "A[1:0]", "~CS", "~RD", "~WR"],
           ["PA[7:0]", "PB[7:0]", "PC[7:0]"], "PIO", width=160, keywords="pio 8255 porta entrada saida", badge="PIO"),
    block("mic.uart", "Interface serial (UART)", MC, ["D[7:0]", "~CS", "~RD", "~WR", ">CLK"], ["TXD", "RXD", "IRQ"],
           "UART", width=160, keywords="uart serial 8251", badge="UART"),
    block("mic.timer", "Temporizador/contador", MC, ["D[7:0]", "~CS", ">CLK", "GATE"], ["OUT", "IRQ"], "TIMER",
           width=160, keywords="timer 8253 contador", badge="TMR"),
    block("mic.pic", "Controlador de interrupções", MC, ["IRQ0", "IRQ1", "IRQ2", "IRQ3", "~INTA"],
           ["INT", "D[7:0]"], "PIC", width=160, keywords="pic 8259 interrupcao", badge="PIC", color=VIOLET),
    block("mic.dma", "Controlador de DMA", MC, ["DREQ", "HLDA", ">CLK"], ["DACK", "HOLD", "A[15:0]"], "DMA",
           width=160, keywords="dma 8237", badge="DMA", color=VIOLET),
    block("mic.addr_decoder", "Decodificador de endereços", MC, ["A15", "A14", "A13", "~MREQ"],
           ["~CS0", "~CS1", "~CS2", "~CS3"], "DEC", width=160, keywords="decodificador 74138 chip select", badge="DEC"),
    block("mic.addr_latch", "Latch de endereços", MC, ["AD[7:0]", "ALE"], ["A[7:0]"], "LATCH", width=160,
           keywords="latch 74373 ale demultiplexacao", badge="LAT"),
    # blocos internos
    frame("mic.core", "Moldura do microprocessador", MI, "Microprocessador", (560, 400), GRAY, "µP",
           "moldura cpu nucleo"),
    sym("mic.alu", "ULA (ALU)", MI, (120, 60), _ALU, [(0.19, 0), (0.81, 0), (0.5, 1), (0.125, 0.5), (0.875, 0.5)],
         "ULA", "ula alu aritmetica logica",
         "html=1;align=center;verticalAlign=middle;fontStyle=1;spacingTop=16;" + ORANGE, "ALU"),
    sym("mic.register8", "Registrador de 8 bits (células)", MI, (160, 40), _CELLS, _CELL_PINS, "REG",
         "registrador bits flags celulas"),
    box("mic.acc", "Acumulador (A)", MI, "Acumulador (A)", BLUE, "A", (140, 40), "acumulador"),
    box("mic.reg", "Registrador de uso geral", MI, "Registrador", BLUE, "R", (140, 40), "registrador"),
    _E("mic.regfile", "Banco de registradores", MI, "vertex",
       "swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;"
       f"resizeParentMax=0;resizeLast=0;collapsible=0;marginBottom=0;html=1;{BLUE}", "Banco de registradores", 160, 0,
       tuple(ChildSpec(_REGISTER_ROW, row) for row in ("B  |  C", "D  |  E", "H  |  L")),
       keywords="banco registradores register file"),
    box("mic.pc", "Contador de programa (PC)", MI, "PC", BLUE, "PC", (140, 40), "program counter contador programa"),
    box("mic.sp", "Ponteiro de pilha (SP)", MI, "SP", BLUE, "SP", (140, 40), "stack pointer pilha"),
    box("mic.ir", "Registrador de instrução (IR)", MI, "IR", BLUE, "IR", (140, 40), "instruction register"),
    box("mic.mar", "Registrador de endereço (MAR)", MI, "MAR", BLUE, "MA", (140, 40), "memory address register"),
    box("mic.mdr", "Registrador de dados (MDR)", MI, "MDR", BLUE, "MD", (140, 40), "memory data register mbr"),
    sym("mic.flags", "Registrador de flags", MI, (160, 40),
         [*_CELLS[:2], *(f"t {20 * i + 10} 27 10 center {f}" for i, f in enumerate("SZ-H-VNC")),
          "t 80 7 8 center FLAGS"], _CELL_PINS, "", "flags status psw", BELOW + CYAN),
    box("mic.cu", "Unidade de controle", MI, "Unidade de controle", VIOLET, "UC", (160, 60), "unidade controle"),
    box("mic.idec", "Decodificador de instruções", MI, "Decodificador de instruções", VIOLET, "ID", (160, 60),
         "decodificador instrucao"),
    box("mic.timing", "Temporização e controle", MI, "Temporização e controle", VIOLET, "T", (160, 60),
         "temporizacao ciclo maquina"),
    box("mic.microrom", "ROM de microprograma", MI, "Memória de microprograma", VIOLET, "µC", (160, 60),
         "microcodigo microprograma"),
    box("mic.agu", "Gerador de endereços (AGU)", MI, "AGU", ORANGE, "AG", (120, 60), "agu enderecos"),
    box("mic.incr", "Incrementador (+1)", MI, "+1", ORANGE, "+1", (60, 40), "incrementador"),
    box("mic.shifter", "Deslocador (barrel shifter)", MI, "Barrel shifter", ORANGE, "≪", (120, 40),
         "deslocador shifter"),
    box("mic.fpu", "Unidade de ponto flutuante", MI, "FPU", ORANGE, "FP", (120, 60), "fpu ponto flutuante"),
    box("mic.mul", "Multiplicador", MI, "Multiplicador", ORANGE, "×", (120, 60), "multiplicador"),
    box("mic.dbuf", "Buffer do barramento de dados", MI, "Buffer de dados", CYAN, "DB", (140, 40), "buffer dados"),
    box("mic.abuf", "Buffer do barramento de endereços", MI, "Buffer de endereços", CYAN, "AB", (140, 40),
         "buffer enderecos"),
    box("mic.icache", "Cache de instruções", MI, "Cache de instruções", GREEN, "I$", (140, 60), "cache instrucoes"),
    box("mic.dcache", "Cache de dados", MI, "Cache de dados", GREEN, "D$", (140, 60), "cache dados"),
    box("mic.stage", "Estágio de pipeline", MI, "IF", BLUE, "IF", (100, 200), "pipeline estagio if id ex mem wb"),
    box("mic.pipereg", "Registrador de pipeline", MI, "", "fillColor=#4F4F4F;strokeColor=#4F4F4F;fontColor=#FFFFFF;",
         "", (16, 200), "registrador pipeline if/id"),
    box("mic.hazard", "Unidade de detecção de conflitos", MI, "Detecção de conflitos", VIOLET, "HZ", (160, 40),
         "hazard conflito"),
    box("mic.forward", "Unidade de adiantamento", MI, "Adiantamento", VIOLET, "FW", (160, 40), "forwarding bypass"),
    box("mic.branch", "Preditor de desvios", MI, "Preditor de desvios", VIOLET, "BP", (160, 40),
         "branch predictor desvio"),
    sym("mic.bus_h", "Barramento interno horizontal", MI, (400, 40), [_BUS_H],
         [(x / 400, y) for y in (0.25, 0.75) for x in range(40, 400, 40)], "Barramento interno de dados",
         "barramento interno horizontal", INSIDE + BLUE),
    sym("mic.bus_v", "Barramento interno vertical", MI, (40, 300), [_BUS_V],
         [(x, y / 300) for x in (0.25, 0.75) for y in range(40, 300, 40)], "", "barramento interno vertical",
         INSIDE + BLUE),
)

# =============================================================================== arquitetura de chips
CA, CF = "chip_arq", "chip_fis"
CHIP: tuple[PaletteEntry, ...] = (
    frame("chip.soc", "SoC / die (moldura)", CA, "SoC", (640, 440), GRAY, "SoC", "soc die chip moldura"),
    frame("chip.cluster", "Cluster de núcleos", CA, "Cluster de CPU", (280, 200), BLUE, "CL", "cluster nucleos"),
    frame("chip.clock_domain", "Domínio de clock", CA, "Domínio de clock", (240, 180),
           "fillColor=none;strokeColor=#7C3AED;fontColor=#7C3AED;", "CK", "dominio clock cdc", True),
    frame("chip.power_domain", "Domínio de energia", CA, "Domínio de energia", (240, 180),
           "fillColor=none;strokeColor=#DC3545;fontColor=#DC3545;", "PD", "dominio energia power upf", True),
    box("chip.cpu", "Núcleo de CPU", CA, "Núcleo CPU", BLUE, "CPU", keywords="cpu nucleo core"),
    box("chip.gpu", "GPU", CA, "GPU", BLUE, "GPU", keywords="gpu grafica"),
    box("chip.npu", "NPU / acelerador de IA", CA, "NPU", BLUE, "NPU", keywords="npu tpu ia acelerador"),
    box("chip.dsp", "DSP", CA, "DSP", BLUE, "DSP", keywords="dsp sinais"),
    box("chip.isp", "ISP (imagem)", CA, "ISP", BLUE, "ISP", keywords="isp imagem camera"),
    box("chip.vpu", "Codec de vídeo", CA, "Codec de vídeo", BLUE, "VPU", keywords="vpu video codec"),
    box("chip.l1", "Cache L1", CA, "Cache L1", GREEN, "L1", (100, 40), "cache l1"),
    box("chip.l2", "Cache L2", CA, "Cache L2", GREEN, "L2", (120, 40), "cache l2"),
    box("chip.l3", "Cache L3 / SLC", CA, "Cache L3 / SLC", GREEN, "L3", (240, 40), "cache l3 slc llc"),
    box("chip.sram", "SRAM interna", CA, "SRAM", GREEN, "SR", keywords="sram memoria"),
    box("chip.rom", "ROM de boot", CA, "ROM de boot", GREEN, "ROM", keywords="rom boot"),
    box("chip.memctl", "Controlador de memória", CA, "Controlador DDR", GREEN, "DDR", keywords="ddr dram controlador"),
    box("chip.mmu", "MMU / TLB", CA, "MMU / TLB", GREEN, "MMU", keywords="mmu tlb"),
    box("chip.noc", "Interconexão (NoC / AXI)", CA, "Interconexão NoC / AXI", ORANGE, "NoC", (400, 40),
         "noc axi interconexao barramento"),
    _E("chip.router", "Roteador de NoC", CA, "vertex", f"rhombus;{INSIDE}fontStyle=1;{ORANGE}", "R", 60, 60,
       keywords="roteador noc malha"),
    box("chip.crossbar", "Crossbar", CA, "Crossbar", ORANGE, "XB", keywords="crossbar matriz"),
    box("chip.bridge", "Ponte AXI–APB", CA, "Ponte AXI–APB", ORANGE, "BR", keywords="ponte apb ahb"),
    box("chip.dma", "Controlador de DMA", CA, "DMA", ORANGE, "DMA", keywords="dma"),
    box("chip.intc", "Controlador de interrupções", CA, "GIC / PLIC", VIOLET, "INT", keywords="interrupcao gic plic"),
    box("chip.security", "Módulo de segurança", CA, "Raiz de confiança", VIOLET, "SEC",
         keywords="seguranca crypto root of trust"),
    box("chip.debug", "Depuração (JTAG)", CA, "JTAG / Debug", VIOLET, "JT", keywords="jtag debug"),
    box("chip.pll", "PLL / geração de clock", CA, "PLL", VIOLET, "PLL", keywords="pll clock"),
    box("chip.pmu", "Gerência de energia (PMU)", CA, "PMU", VIOLET, "PMU", keywords="pmu energia"),
    box("chip.pcie", "PCIe", CA, "PCIe", CYAN, "PCI", keywords="pcie"),
    box("chip.usb", "USB", CA, "USB", CYAN, "USB", keywords="usb"),
    box("chip.eth", "Ethernet MAC", CA, "Ethernet MAC", CYAN, "ETH", keywords="ethernet rede mac"),
    box("chip.serdes", "SerDes / PHY", CA, "SerDes PHY", CYAN, "PHY", keywords="serdes phy"),
    box("chip.periph", "Periféricos (UART, SPI, I²C)", CA, "UART · SPI · I²C", CYAN, "SPI",
        keywords="uart spi i2c gpio"),
    box("chip.gpio", "GPIO", CA, "GPIO", CYAN, "IO", keywords="gpio pinos"),
    box("chip.adc", "ADC / DAC", CA, "ADC / DAC", CYAN, "ADC", keywords="adc dac conversor analogico"),
    # físico, encapsulamento e FPGA
    frame("chip.package", "Substrato do encapsulamento", CF, "Substrato", (520, 60), GREEN, "SUB", "substrato package"),
    frame("chip.interposer", "Interposer", CF, "Interposer de silício", (440, 40), VIOLET, "INP", "interposer 2.5d"),
    box("chip.chiplet", "Chiplet", CF, "Chiplet", BLUE, "CH", (120, 80), "chiplet die"),
    sym("chip.hbm", "Memória HBM (pilha)", CF, (100, 80),
         ["r 0 60 100 20", "r 0 40 100 20", "r 0 20 100 20", "r 0 0 100 20", "dash",
          "s M 20 0 L 20 80 M 50 0 L 50 80 M 80 0 L 80 80", "solid"], [(0, .5), (1, .5), (.5, 1), (.5, 0)], "HBM",
         "hbm dram pilha tsv", BELOW + GREEN),
    sym("chip.bumps", "Linha de bumps", CF, (400, 20), [f"e {10 + 20 * i} 2 16 16" for i in range(19)],
         [(0.5, 0), (0.5, 1)], "", "bumps solda c4 esferas", BELOW + GRAY),
    sym("chip.pads", "Anel de pads (E/S)", CF, (240, 240),
         ["r 0 0 240 240", "r 30 30 180 180", *(f"r {x} {y} 16 16" for i in range(8) for x, y in (
             (38 + 21 * i, 7), (38 + 21 * i, 217), (7, 38 + 21 * i), (217, 38 + 21 * i)))],
         [(.5, 0), (.5, 1), (0, .5), (1, .5)], "Núcleo", "pads anel io ring floorplan", INSIDE),
    box("chip.macro", "Macro / bloco de floorplan", CF, "Macro", GRAY, "M", (160, 100), "macro floorplan ip"),
    sym("chip.stdcells", "Linhas de células-padrão", CF, (200, 100),
         ["r 0 0 200 100", "s M 0 20 L 200 20 M 0 40 L 200 40 M 0 60 L 200 60 M 0 80 L 200 80",
          "s M 30 0 L 30 20 M 80 0 L 80 20 M 120 0 L 120 20 M 50 20 L 50 40 M 140 20 L 140 40 M 20 40 L 20 60 "
          "M 90 40 L 90 60 M 160 40 L 160 60 M 60 60 L 60 80 M 110 60 L 110 80 M 40 80 L 40 100 M 150 80 L 150 100"],
         [(.5, 0), (.5, 1), (0, .5), (1, .5)], "Células-padrão", "standard cells rtl", BELOW + BLUE),
    box("chip.metal", "Camada de metal", CF, "Metal 1", ORANGE, "M1", (320, 24), "metal camada beol"),
    box("chip.oxide", "Camada de óxido", CF, "Óxido (SiO₂)", CYAN, "OX", (320, 24), "oxido dieletrico"),
    box("chip.silicon", "Substrato de silício", CF, "Substrato p-Si", GRAY, "Si", (320, 60), "silicio substrato feol"),
    sym("chip.cmos_inv", "Inversor CMOS", CF, (80, 120),
         ["s M 40 0 L 40 21 L 28 21 M 28 39 L 40 39 L 40 81 L 28 81 M 28 99 L 40 99 L 40 120 M 40 60 L 80 60",
          "s M 0 60 L 12 60 M 12 30 L 12 90 M 12 90 L 22 90 M 22 80 L 22 100 M 22 20 L 22 40 M 12 30 L 14 30",
          "e 14 26 8 8", "w 2", "s M 28 18 L 28 42 M 28 78 L 28 102", "w 1", "t 46 6 9 left VDD",
          "t 46 114 9 left VSS"], [(0, .5), (1, .5), (.5, 0), (.5, 1)], "", "cmos inversor transistor"),
    block("chip.lut", "LUT de FPGA", CF, ["I0", "I1", "I2", "I3"], ["O"], "LUT4", keywords="fpga lut", badge="LUT"),
    box("chip.clb", "CLB (bloco lógico de FPGA)", CF, "CLB", BLUE, "CLB", (80, 80), "fpga clb fatia"),
    box("chip.bram", "BRAM de FPGA", CF, "BRAM", GREEN, "BR", (60, 120), "fpga bram"),
    sym("chip.switchbox", "Matriz de chaveamento (FPGA)", CF, (60, 60),
         ["r 0 0 60 60", "s M 0 20 L 60 40 M 0 40 L 60 20 M 20 0 L 40 60 M 40 0 L 20 60"],
         [(0, .5), (1, .5), (.5, 0), (.5, 1)], "", "fpga roteamento switch", BELOW + ORANGE),
)

# =============================================================================== quântica
QA, QL = "qua_arq", "qua_log"
_JJ = ["r {0} {1} 14 14", "s M {0} {1} L {2} {3} M {2} {1} L {0} {3}"]


def _junction(x: float, y: float) -> list[str]:
    """Junção Josephson: quadrado com X, centrado no ponto."""
    a, b, c, d = x - 7, y - 7, x + 7, y + 7
    return [op.format(f"{a:g}", f"{b:g}", f"{c:g}", f"{d:g}") for op in _JJ]


def _qubit(key: str, title: str, value: str, color: str, keywords: str) -> PaletteEntry:
    return _E(key, title, QA, "vertex", f"ellipse;{INSIDE}aspect=fixed;fontStyle=1;{color}", value, 50, 50,
              keywords=keywords)


_MEANDER = ("s M 0 30 L 10 30 L 10 12 Q 10 5 16 5 Q 22 5 22 12 L 22 48 Q 22 55 28 55 Q 34 55 34 48 L 34 12 "
            "Q 34 5 40 5 Q 46 5 46 12 L 46 48 Q 46 55 52 55 Q 58 55 58 48 L 58 12 Q 58 5 64 5 Q 70 5 70 12 "
            "L 70 30 L 80 30")
_PATCH = ["r 0 0 160 160", "s M 40 0 L 40 160 M 80 0 L 80 160 M 120 0 L 120 160 M 0 40 L 160 40 M 0 80 L 160 80 "
          "M 0 120 L 160 120", *(f"d {x} {y} 5" for x in range(0, 161, 40) for y in range(0, 161, 40)),
          *(f"t {20 + 40 * i} {20 + 40 * j} 14 center {'XZ'[(i + j) % 2]}" for i in range(4) for j in range(4))]

QUANTUM_ARCH: tuple[PaletteEntry, ...] = (
    frame("qa.qpu", "QPU (moldura)", QA, "QPU", (420, 300), BLUE, "QPU", "qpu processador quantico chip"),
    _qubit("qa.data", "Qubit de dados", "D", BLUE, "qubit dados data"),
    _qubit("qa.ancilla", "Qubit auxiliar (ancilla)", "A", ORANGE, "qubit ancilla auxiliar medicao"),
    _qubit("qa.coupler_node", "Acoplador ajustável", "C", GRAY, "acoplador tunable coupler"),
    sym("qa.transmon", "Transmon", QA, (80, 80),
         ["s M 40 0 L 40 15 M 40 65 L 40 80 M 20 15 L 60 15 M 20 65 L 60 65 M 20 15 L 20 33 M 20 47 L 20 65 "
          "M 60 15 L 60 36 M 60 44 L 60 65", *_junction(20, 40), "w 2", "s M 50 36 L 70 36 M 50 44 L 70 44", "w 1"],
         [(.5, 0), (.5, 1)], "Transmon", "transmon supercondutor qubit"),
    sym("qa.squid", "SQUID (qubit ajustável)", QA, (80, 80),
         ["s M 40 0 L 40 15 M 40 65 L 40 80 M 20 15 L 60 15 L 60 65 L 20 65 Z", *_junction(20, 40),
          *_junction(60, 40), "t 40 40 12 center Φ"], [(.5, 0), (.5, 1)], "SQUID", "squid fluxo laco"),
    two("qa.jj", "Junção Josephson", QA, _junction(30, 20), "JJ", "josephson juncao", (23, 37)),
    sym("qa.resonator", "Ressonador de leitura", QA, (80, 60), [_MEANDER], SIDES, "Ressonador",
         "ressonador cpw leitura"),
    two("qa.coupling", "Acoplamento capacitivo", QA, ["w 2", "s M 27 8 L 27 32 M 33 8 L 33 32"], "Cg",
         "acoplamento capacitivo", (27, 33)),
    sym("qa.surface", "Código de superfície", QA, (160, 160), _PATCH, [(0, .5), (1, .5), (.5, 0), (.5, 1)],
         "Código de superfície (d=5)", "surface code correcao erros qec"),
    sym("qa.iontrap", "Armadilha de íons", QA, (200, 80),
         ["r 0 0 60 20", "r 70 0 60 20", "r 140 0 60 20", "r 0 60 60 20", "r 70 60 60 20", "r 140 60 60 20", "dash",
          "s M 0 40 L 200 40", "solid", *(f"d {x} 40 6" for x in (40, 70, 100, 130, 160))], SIDES,
         "Armadilha de íons", "ions aprisionados trap"),
    sym("qa.neutral", "Matriz de átomos neutros", QA, (120, 120),
         ["r 0 0 120 120", *(f"l {x - 9} {y - 9} 18 18" for x in (20, 60, 100) for y in (20, 60, 100)),
          *(f"d {x} {y} 4" for x in (20, 60, 100) for y in (20, 60, 100))], [(0, .5), (1, .5), (.5, 0), (.5, 1)],
         "Átomos neutros", "atomos neutros pinca optica rydberg"),
    sym("qa.beamsplitter", "Divisor de feixe (fotônica)", QA, (60, 60),
         ["r 10 10 40 40", "s M 10 50 L 50 10 M 0 30 L 60 30 M 30 0 L 30 60"], [(0, .5), (1, .5), (.5, 0), (.5, 1)],
         "BS", "fotonica divisor feixe beam splitter"),
    frame("qa.stage300k", "Estágio 300 K (ambiente)", QA, "300 K", (520, 90), ORANGE, "300", "temperatura ambiente"),
    frame("qa.stage4k", "Estágio 4 K", QA, "4 K", (520, 90), VIOLET, "4K", "criostato 4k pulse tube"),
    frame("qa.stage100mk", "Estágio 100 mK", QA, "100 mK", (520, 90), CYAN, "mK", "criostato cold plate"),
    frame("qa.stage20mk", "Câmara de mistura (20 mK)", QA, "20 mK", (520, 110), BLUE, "20m",
           "criostato diluicao camara mistura"),
    two("qa.attenuator", "Atenuador", QA, ["r 10 8 40 24", "t 30 20 10 center −20dB"], "", "atenuador db", (10, 50)),
    two("qa.filter", "Filtro passa-baixa", QA,
         ["r 10 5 40 30", "s M 16 15 L 28 15 Q 36 15 42 28"], "", "filtro passa baixa", (10, 50)),
    sym("qa.circulator", "Circulador", QA, (60, 60),
         ["e 10 10 40 40", "s M 0 30 L 10 30 M 50 30 L 60 30 M 30 50 L 30 60 M 21 34 C 17 16 43 16 39 34",
          "k 39 38 36 32 42 32"], [(0, .5), (1, .5), (.5, 1)], "", "circulador isolador"),
    two("qa.amp", "Amplificador HEMT / TWPA", QA, ["f M 14 2 L 14 38 L 48 20 Z"], "HEMT", "amplificador hemt jpa twpa",
         (14, 48)),
    sym("qa.mixer", "Misturador IQ", QA, (60, 60),
         ["e 10 10 40 40", "s M 16 16 L 44 44 M 44 16 L 16 44 M 0 30 L 10 30 M 50 30 L 60 30 M 30 50 L 30 60"],
         [(0, .5), (1, .5), (.5, 1)], "LO", "misturador iq mixer"),
    box("qa.awg", "Gerador de pulsos (AWG)", QA, "AWG / DAC", GRAY, "AWG", keywords="awg dac pulsos"),
    box("qa.digitizer", "Digitalizador (ADC)", QA, "Digitalizador ADC", GRAY, "ADC",
        keywords="adc leitura digitalizador"),
    box("qa.fpga", "Controlador em tempo real", QA, "Controle em FPGA", VIOLET, "FPGA",
        keywords="fpga controle tempo real"),
    box("qa.cryocmos", "Controle cryo-CMOS", QA, "Cryo-CMOS", VIOLET, "CC", keywords="cryo cmos"),
    box("qa.decoder", "Decodificador de erros (QEC)", QA, "Decodificador QEC", VIOLET, "QEC",
         keywords="qec decodificador sindrome"),
    box("qa.laser", "Sistema de laser", QA, "Laser", ORANGE, "LAS", keywords="laser optica"),
    box("qa.compiler", "Compilador / transpiler", QA, "Compilador quântico", GREEN, "QC",
        keywords="compilador transpiler"),
    box("qa.host", "Computador clássico", QA, "Computador clássico", GREEN, "PC", keywords="host classico"),
    wire("qa.link", "Acoplamento entre qubits", QA, "edgeStyle=none;strokeWidth=3;strokeColor=#019BCD;", "",
          "acoplamento qubits ligacao"),
    wire("qa.microwave", "Linha de micro-ondas (XY)", QA, "strokeColor=#FE7D05;strokeWidth=2;endArrow=block;endSize=6;",
          "XY", "micro-ondas drive controle"),
    wire("qa.flux", "Linha de fluxo (Z)", QA, "strokeColor=#7C3AED;strokeWidth=2;endArrow=block;endSize=6;", "Z",
          "fluxo z bias"),
    wire("qa.readout", "Linha de leitura", QA, "strokeColor=#007A4F;strokeWidth=2;endArrow=block;endSize=6;", "RO",
          "leitura readout"),
    wire("qa.optical", "Enlace óptico / fotônico", QA, "strokeColor=#DC3545;dashed=1;endArrow=block;endSize=6;", "",
          "optico fotonico enlace"),
)

_GATE_STYLE = (f"rounded=0;html=1;align=center;verticalAlign=middle;fontSize=16;{PINS_FLAG}=1;"
               f"points={points_value([*SIDES, (.5, 0), (.5, 1)])};")


def _qgate(key: str, title: str, value: str, color: str = BLUE, keywords: str = "", width: float = 40) -> PaletteEntry:
    size = "" if len(value) <= 2 or width > 40 else "fontSize=12;"
    return _E(key, title, QL, "vertex", _GATE_STYLE.replace("fontSize=16;", size or "fontSize=16;") + color, value,
              width, 40, keywords=f"porta quantica {keywords}", badge=value if len(value) <= 3 else value[:2])


def _multi(key: str, title: str, lines: int, body: Sequence[str], keywords: str, color: str = "") -> PaletteEntry:
    """Porta de vários qubits (linhas a cada 40 px): cada linha tem um pino de entrada e um de saída."""
    height = 40 * lines
    ys = [20 + 40 * i for i in range(lines)]
    wires = "s " + " ".join(f"M 0 {y} L 40 {y}" for y in ys)
    pins = [(x, y / height) for x in (0, 1) for y in ys]
    return sym(key, title, QL, (40, height), [wires, *body], pins, "", f"porta quantica {keywords}",
                BELOW + color)


def _target(y: int) -> list[str]:
    return [f"e 9 {y - 11} 22 22", f"s M 9 {y} L 31 {y} M 20 {y - 11} L 20 {y + 11}"]


def _swap(y: int) -> str:
    return f"s M 13 {y - 7} L 27 {y + 7} M 27 {y - 7} L 13 {y + 7}"


def _ublock(key: str, title: str, value: str, lines: int, keywords: str, color: str = VIOLET,
            width: int = 80) -> PaletteEntry:
    height = 40 * lines
    pins = [(x, (20 + 40 * i) / height) for x in (0, 1) for i in range(lines)]
    style = (f"rounded=0;{INSIDE}fontSize=14;{PINS_FLAG}=1;points={points_value(pins)};{color}")
    return _E(key, title, QL, "vertex", style, value, width, height, keywords=f"porta quantica {keywords}",
              badge=value[:3])


def _ket(key: str, title: str, value: str, pin: Pin, keywords: str) -> PaletteEntry:
    align = "right" if pin[0] else "left"
    style = f"text;html=1;align={align};verticalAlign=middle;fontSize=16;{PINS_FLAG}=1;points={points_value([pin])};"
    return _E(key, title, QL, "vertex", style, value, 50, 40, keywords=keywords, badge=value)


QUANTUM_LOGIC: tuple[PaletteEntry, ...] = (
    _ket("ql.ket0", "Estado inicial |0⟩", "|0⟩", (1, 0.5), "ket zero qubit inicial"),
    _ket("ql.ket1", "Estado inicial |1⟩", "|1⟩", (1, 0.5), "ket um qubit inicial"),
    _ket("ql.ketplus", "Estado |+⟩", "|+⟩", (1, 0.5), "ket mais superposicao"),
    _ket("ql.ketpsi", "Estado |ψ⟩", "|ψ⟩", (1, 0.5), "ket psi estado generico"),
    _ket("ql.out", "Estado de saída", "|ψ'⟩", (0, 0.5), "saida estado final"),
    _qgate("ql.h", "Hadamard (H)", "H", BLUE, "hadamard superposicao"),
    _qgate("ql.x", "Pauli-X (NOT)", "X", ORANGE, "pauli x not"),
    _qgate("ql.y", "Pauli-Y", "Y", ORANGE, "pauli y"),
    _qgate("ql.z", "Pauli-Z", "Z", ORANGE, "pauli z"),
    _qgate("ql.i", "Identidade (I)", "I", GRAY, "identidade"),
    _qgate("ql.s", "Fase (S)", "S", GREEN, "fase s"),
    _qgate("ql.sdg", "S adjunta (S†)", "S†", GREEN, "sdg adjunta"),
    _qgate("ql.t", "Porta T (π/8)", "T", GREEN, "t pi/8"),
    _qgate("ql.tdg", "T adjunta (T†)", "T†", GREEN, "tdg adjunta"),
    _qgate("ql.sx", "Raiz de X (√X)", "√X", ORANGE, "sx raiz"),
    _qgate("ql.p", "Fase P(θ)", "P(θ)", GREEN, "fase phase", 60),
    _qgate("ql.rx", "Rotação Rx(θ)", "Rx(θ)", VIOLET, "rotacao rx", 60),
    _qgate("ql.ry", "Rotação Ry(θ)", "Ry(θ)", VIOLET, "rotacao ry", 60),
    _qgate("ql.rz", "Rotação Rz(θ)", "Rz(θ)", VIOLET, "rotacao rz", 60),
    _qgate("ql.u", "Unitária U(θ,φ,λ)", "U(θ,φ,λ)", VIOLET, "unitaria u3", 80),
    _multi("ql.cnot", "CNOT (CX)", 2, ["s M 20 20 L 20 60", "d 20 20 5", *_target(60)], "cnot cx controlada not"),
    _multi("ql.cnot_up", "CNOT invertida", 2, ["s M 20 20 L 20 60", "d 20 60 5", *_target(20)], "cnot invertida"),
    _multi("ql.cz", "CZ (controlada Z)", 2, ["s M 20 20 L 20 60", "d 20 20 5", "d 20 60 5"], "cz controlada z"),
    _multi("ql.cu", "U controlada", 2, ["s M 20 20 L 20 60", "d 20 20 5", "r 5 45 30 30", "t 20 60 16 center U"],
           "cu controlada unitaria"),
    _multi("ql.swap", "SWAP", 2, ["s M 20 20 L 20 60", _swap(20), _swap(60)], "swap troca"),
    _multi("ql.iswap", "iSWAP", 2, ["r 5 5 30 70", "t 20 40 10 center iSW"], "iswap", BLUE),
    _multi("ql.toffoli", "Toffoli (CCX)", 3, ["s M 20 20 L 20 100", "d 20 20 5", "d 20 60 5", *_target(100)],
           "toffoli ccx ccnot"),
    _multi("ql.fredkin", "Fredkin (CSWAP)", 3, ["s M 20 20 L 20 100", "d 20 20 5", _swap(60), _swap(100)],
           "fredkin cswap"),
    sym("ql.control", "Ponto de controle", QL, (20, 40), ["s M 0 20 L 20 20 M 10 0 L 10 40", "d 10 20 5"],
         [*SIDES, (.5, 0), (.5, 1)], "", "controle ponto"),
    sym("ql.anticontrol", "Controle negado (|0⟩)", QL, (20, 40), ["s M 0 20 L 20 20 M 10 0 L 10 40", "e 5 15 10 10"],
         [*SIDES, (.5, 0), (.5, 1)], "", "controle aberto negado"),
    sym("ql.measure", "Medição", QL, (40, 40),
         ["r 0 0 40 40", "s M 8 28 C 10 13 30 13 32 28 M 20 28 L 31 10", "k 32 8 27 11 31 14"], [*SIDES, (.5, 1)], "",
         "medicao measure", BELOW + GRAY),
    _qgate("ql.reset", "Reset para |0⟩", "|0⟩", GRAY, "reset"),
    sym("ql.barrier", "Barreira", QL, (10, 120), ["dash", "w 2", "s M 5 0 L 5 120", "solid"], [(.5, 0), (.5, 1)], "",
         "barreira barrier", BELOW + "strokeColor=#6C757D;"),
    _ublock("ql.u2", "Unitária de 2 qubits", "U", 2, "unitaria dois"),
    _ublock("ql.u3", "Unitária de 3 qubits", "U", 3, "unitaria tres"),
    _ublock("ql.qft", "Transformada de Fourier (QFT)", "QFT", 3, "qft fourier"),
    _ublock("ql.iqft", "QFT inversa", "QFT†", 3, "iqft fourier inversa"),
    _ublock("ql.oracle", "Oráculo", "Oráculo<br>U<sub>f</sub>", 3, "oraculo grover deutsch", ORANGE),
    _ublock("ql.diffuser", "Difusor de Grover", "Difusor", 3, "grover difusor amplitude", GREEN),
    sym("ql.bloch", "Esfera de Bloch", QL, (120, 120),
         ["e 10 10 100 100", "dash", "l 10 44 100 32", "s M 60 60 L 60 10 M 60 60 L 106 60", "solid",
          "w 2", "s M 60 60 L 88 28", "w 1", "k 90 26 83 29 88 33", "t 60 4 10 center |0⟩", "t 60 117 10 center |1⟩",
          "t 98 24 10 center |ψ⟩"], [(0, .5), (1, .5)], "", "bloch esfera estado"),
    wire("ql.wire", "Fio quântico", QL, keywords="fio qubit linha"),
    wire("ql.cwire", "Fio clássico (linha dupla)", QL, "shape=link;width=3;", keywords="fio classico bit"),
    wire("ql.controlled", "Controle clássico", QL, "dashed=1;endArrow=block;endSize=6;",
    keywords="controle classico if"),
)

# =============================================================================== registro
CIRCUIT_CATEGORIES: tuple[PaletteCategory, ...] = (
    PaletteCategory(PA, "Eletrônica – Passivos e Chaves"),
    PaletteCategory(SO, "Eletrônica – Fontes e Medição"),
    PaletteCategory(SE, "Eletrônica – Semicondutores e CIs"),
    PaletteCategory(LG, "Lógica – Portas e Sinais"),
    PaletteCategory(LB, "Lógica – Blocos e Flip-flops"),
    PaletteCategory(MC, "Microprocessadores – CPUs e CIs"),
    PaletteCategory(MI, "Microprocessadores – Blocos Internos"),
    PaletteCategory(CA, "Chips – Arquitetura de SoC"),
    PaletteCategory(CF, "Chips – Físico e FPGA"),
    PaletteCategory(QA, "Quântica – Arquitetura"),
    PaletteCategory(QL, "Quântica – Circuitos Lógicos"),
    PaletteCategory(LI, "Fios e Barramentos"),
    *LEVEL_CATEGORIES,
)
CIRCUIT_ENTRIES = (*ELECTRONIC, *LOGIC, *MICRO, *CHIP, *QUANTUM_ARCH, *QUANTUM_LOGIC, *WIRES, *LEVEL_ENTRIES)
LEVELS = "Circuitos – Níveis de projeto"
DOMAINS = "Circuitos – Domínios"
_AN = "anotacoes"
CIRCUIT_DIAGRAMS: tuple[DiagramType, ...] = (
    DiagramType("lvl_schematic", "Esquemático", LEVELS, (PA, SO, SE, LG, LI, _AN),
                "Componentes e fios com pinos: resistores, transistores, CIs e portas lógicas."),
    DiagramType("lvl_block", "Diagrama de Blocos / Arquitetura", LEVELS, (MC, MI, LB, LI, _AN),
                "Blocos funcionais e barramentos: CPU, memórias, periféricos, registradores e controle."),
    DiagramType("lvl_layout", "Layout", LEVELS, (LM, LP, CF, _AN),
                "Máscaras do CI (difusão, polissilício, metais, vias), células e placas (PCB)."),
    DiagramType("lvl_inside", "Interior de um CI", LEVELS, (INT, CF, _AN),
                "Die, fios de solda, leadframe, encapsulamento e cortes transversais."),
    DiagramType("lvl_cmos", "Porta Lógica CMOS", LEVELS, (CM, LG, LI, _AN),
                "Transistores NMOS/PMOS e portas em nível de transistor: inversor, NAND, NOR, XOR, SRAM."),
    DiagramType("lvl_uarch", "Microarquitetura", LEVELS, (UA, MI, LI, _AN),
                "Busca, decodificação, renomeação, ROB, escalonador, portas de execução e caches."),
    DiagramType("lvl_soc", "SoC – System on Chip", LEVELS, (CA, LI, _AN),
                "Núcleos, GPU, NPU, caches, interconexão, memória e periféricos no mesmo chip."),
    DiagramType("lvl_dieshot", "Die shot", LEVELS, (DS, _AN),
                "Vista estilizada do die: núcleos, SRAM, PHYs, pads, rótulos e escala."),
    DiagramType("electronic", "Circuito Eletrônico", DOMAINS, (PA, SO, SE, LI, _AN),
                "Esquemático com passivos, fontes, semicondutores e circuitos integrados."),
    DiagramType("logic", "Circuito Lógico", DOMAINS, (LG, LB, LI, _AN),
                "Portas lógicas, flip-flops, multiplexadores, registradores e memórias."),
    DiagramType("microprocessor", "Microprocessador Eletrônico", DOMAINS, (MC, MI, LI, _AN),
                "CPU com pinagem, encapsulamentos, ULA, registradores, controle e barramentos."),
    DiagramType("chip", "Arquitetura de Circuitos para Chips", DOMAINS, (CA, CF, LI, _AN),
                "Núcleos, caches, interconexão, E/S, floorplan, chiplets e FPGA."),
    DiagramType("quantum_arch", "Arquitetura de Circuito Quântico", DOMAINS, (QA, LI, _AN),
                "Qubits, acopladores, ressonadores, criostato, controle e correção de erros."),
    DiagramType("quantum_logic", "Circuito Lógico Quântico", DOMAINS, (QL, _AN),
                "Portas quânticas, controles, medições, oráculos e QFT."),
)
