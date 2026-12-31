"""Gera ``samples/exemplo_circuitos.drawio``: uma página para cada nível de projeto e domínio de circuito.

Uso:  python scripts/make_circuit_sample.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from konektron.domain.model import DiagramDocument, DiagramPage, Point  # noqa: E402
from konektron.domain.stencil import oriented, pins_of, rotated  # noqa: E402
from konektron.domain.uml_catalog import UmlCatalog  # noqa: E402
from konektron.infrastructure.drawio_codec import DrawioCodec  # noqa: E402

catalog = UmlCatalog()
PinRef = int | tuple[float, float] | None


class Sheet:
    """Página com atalhos para posicionar símbolos e ligar pinos (pelo número)."""

    def __init__(self, name: str) -> None:
        self.page = DiagramPage.blank(name)

    def add(self, key: str, x: float, y: float, text: str | None = None, w: float = 0, h: float = 0,
            turns: int = 0) -> str:
        cell = catalog.instantiate(key, self.page, x, y)[0]
        assert cell.geometry is not None
        g = cell.geometry
        g.width, g.height = w or g.width, h or g.height
        for _ in range(turns):  # x, y continua sendo o canto superior esquerdo depois de girar
            cell.style = rotated(cell.style)
            g.width, g.height = g.height, g.width
        if text is not None:
            cell.label = text
        return cell.id

    def link(self, source: str, target: str, a: PinRef = None, b: PinRef = None, key: str = "wire.wire",
             text: str = "", via: list[tuple[float, float]] | None = None) -> None:
        edge = catalog.create_edge(key, self.page, source, target)
        edge.label = text
        values: dict[str, str | None] = {}
        for prefix, cell_id, pin in (("exit", source, a), ("entry", target, b)):
            if pin is not None:
                x, y = pins_of(self.page.get(cell_id).style)[pin] if isinstance(pin, int) else pin
                values |= {f"{prefix}X": f"{x:.4g}", f"{prefix}Y": f"{y:.4g}", f"{prefix}Dx": "0", f"{prefix}Dy": "0",
                           f"{prefix}Perimeter": "0"}
        edge.style = edge.style.with_values(values)
        assert edge.geometry is not None
        edge.geometry.points = [Point(x, y) for x, y in via or ()]

    def pin(self, cell_id: str, index: int) -> tuple[float, float]:
        """Posição de um pino na página."""
        cell = self.page.get(cell_id)
        g = cell.geometry
        assert g is not None
        x, y = oriented(*pins_of(cell.style)[index], cell.style)
        return g.x + g.width * x, g.y + g.height * y

    def drop(self, upper: str, lower: str, key: str) -> None:
        """Ligação vertical reta no meio do trecho em que os dois blocos ficam um sobre o outro."""
        a, b = self.page.get(upper).geometry, self.page.get(lower).geometry
        assert a is not None and b is not None
        x = (max(a.x, b.x) + min(a.x + a.width, b.x + b.width)) / 2
        self.link(upper, lower, ((x - a.x) / a.width, 1), ((x - b.x) / b.width, 0), key)

    def dots(self, *points: tuple[float, float]) -> None:
        for x, y in points:
            self.add("wire.junction", x - 5, y - 5)


def schematic() -> DiagramPage:
    s = Sheet("Esquemático")
    source = s.add("ele.vac", 90, 230, "127 V", turns=1)
    trafo = s.add("ele.transformer", 160, 220, "T1 – 12 V")
    bridge = s.add("ele.bridge", 300, 220, "BR1")
    s.page.get(bridge).style = s.page.get(bridge).style.with_value("spacingLeft", "50")  # texto longe do fio
    cap = s.add("ele.capacitor_pol", 430, 290, "C1<br>1000 µF", turns=1)
    reg = s.add("ele.regulator", 510, 240, "7805")
    cap2 = s.add("ele.capacitor", 670, 290, "C2<br>100 nF", turns=1)
    res = s.add("ele.resistor", 750, 240, "R1 330 Ω")
    led = s.add("ele.led", 850, 290, "LED1", turns=1)
    grounds = [s.add("ele.ground", x, 380) for x in (430, 550, 670, 850)]
    minus = s.add("ele.ground", 250, 330)
    s.link(source, trafo, 0, 0)
    s.link(source, trafo, 1, 1)
    s.link(trafo, bridge, 2, 2)
    s.link(trafo, bridge, 3, 3)
    s.link(bridge, minus, 0, 0)
    s.link(bridge, reg, 1, 0)
    s.link(reg, cap, 0, 0)
    s.link(cap, grounds[0], 1, 0)
    s.link(reg, grounds[1], 2, 0)
    s.link(reg, res, 1, 0)
    s.link(reg, cap2, 1, 0)
    s.link(cap2, grounds[2], 1, 0)
    s.link(res, led, 1, 0)
    s.link(led, grounds[3], 1, 0)
    s.dots((450, 260), (690, 260))
    s.add("gen.text", 90, 120, "<b>Fonte linear de 5 V</b>", 300, 30)
    return s.page


def blocks() -> DiagramPage:
    s = Sheet("Diagrama de blocos")
    cpu = s.add("mic.cpu8", 80, 160)
    rom = s.add("mic.rom", 480, 80, "ROM 32 KB")
    ram = s.add("mic.ram", 480, 220, "RAM 32 KB")
    pio = s.add("mic.pio", 480, 370, "PIO")
    clock = s.add("log.clock", 80, 60, "CLK 4 MHz")
    leds = s.add("mic.reg", 760, 420, "Teclado e display")
    for chip, address in ((rom, 0), (ram, 0), (pio, 1)):
        s.link(cpu, chip, 8, address, "wire.address_bus")
    (_, y0), (_, y1) = s.pin(cpu, 9), s.pin(pio, 0)
    s.link(cpu, pio, 9, 0, "wire.data_bus", via=[(430, y0), (430, y1)])
    s.link(ram, rom, 4, 3, "wire.data_bus", "D[7:0]")
    s.link(clock, cpu, 0, 0, "wire.clock", "")
    s.link(pio, leds, 5, None, "wire.bus", "")
    return s.page


def layout() -> DiagramPage:
    s = Sheet("Layout")
    s.add("gen.text", 60, 20, "<b>Células-padrão (máscaras)</b>", 300, 30)
    for key, x in (("lay.inv", 60), ("lay.nand2", 160), ("lay.nor2", 300)):
        s.add(key, x, 60)
    s.add("lay.dimension", 60, 290, "W = 100λ", 100)
    legend = [("lay.nwell", "Poço N"), ("lay.pdiff", "Difusão P+"), ("lay.ndiff", "Difusão N+"),
              ("lay.poly", "Polissilício"), ("lay.metal1", "Metal 1")]
    for i, (key, text) in enumerate(legend):
        s.add(key, 60 + 110 * i, 340, text, 100, 30)
    s.add("gen.text", 640, 20, "<b>Placa (PCB)</b>", 300, 30)
    s.add("pcb.board", 640, 60, "Placa v1.0", 420, 310)
    chip = s.add("pcb.soic8", 780, 160)
    r1 = s.add("pcb.0805", 960, 130, "R1")
    c1 = s.add("pcb.0805", 960, 220, "C1")
    header = s.add("pcb.header", 780, 330, "J1")
    via = s.add("pcb.via", 720, 240)
    for x, y in ((650, 70), (1010, 70), (650, 320), (1010, 320)):
        s.add("pcb.hole", x, y)
    s.link(chip, r1, 7, 0, "pcb.top")
    s.link(chip, c1, 5, 0, "pcb.top")
    s.link(chip, via, 3, 0, "pcb.top")
    s.link(via, header, 0, 0, "pcb.bottom")
    return s.page


def interior() -> DiagramPage:
    s = Sheet("Interior de um CI")
    s.add("int.opened", 60, 60)
    s.add("gen.text", 60, 250, "CI aberto: leadframe, die e fios de ouro", 320, 30)
    s.add("int.wirebond", 440, 60)
    s.add("int.flipchip", 440, 230)
    s.add("int.cmos", 60, 320)
    s.add("int.beol", 850, 60)
    s.add("int.finfet", 440, 430)
    s.add("int.gaa", 650, 430)
    return s.page


def cmos() -> DiagramPage:
    s = Sheet("Porta lógica CMOS")
    for key, title, x in (("cmos.inv", "Inversor", 60), ("cmos.nand2", "NAND2", 220), ("cmos.nor2", "NOR2", 430),
                          ("cmos.xor2", "XOR2", 640), ("cmos.aoi21", "AOI21", 850)):
        s.add("gen.text", x, 30, f"<b>{title}</b>", 120, 30)
        s.add(key, x, 70)
    s.add("cmos.sram6t", 60, 380)
    s.add("cmos.dram", 380, 380)
    inverter = s.add("cmos.tgate", 580, 400, "Porta de transmissão")
    load = s.add("cmos.load", 720, 460)
    s.link(inverter, load, 1, 0)
    return s.page


def microarchitecture() -> DiagramPage:
    s = Sheet("Microarquitetura")
    s.add("ua.frontend", 40, 40, w=760, h=170)
    s.add("ua.backend", 40, 230, w=760, h=270)
    s.add("ua.memory", 40, 520, w=760, h=150)
    bpu = s.add("ua.bpu", 60, 80, w=140)
    icache = s.add("ua.l1i", 60, 150, w=140)
    fetch = s.add("ua.fetch", 240, 110)
    decode = s.add("ua.decode", 400, 110)
    queue = s.add("ua.uopq", 570, 110)
    rename = s.add("ua.rename", 590, 260)
    rob = s.add("ua.rob", 260, 260, w=280)
    retire = s.add("ua.retire", 80, 260)
    scheduler = s.add("ua.sched", 260, 350, w=490)
    units = [s.add(key, 270 + 100 * i, 440, w=80) for i, key in enumerate(("ua.alu", "ua.mul", "ua.fpu", "ua.bru",
                                                                          "ua.agu"))]
    l1d = s.add("ua.l1d", 620, 560)
    stores = s.add("ua.stq", 420, 565)
    l2 = s.add("ua.l2", 180, 560)
    for a, b in ((bpu, fetch), (icache, fetch), (fetch, decode), (decode, queue), (queue, rename), (rename, rob),
                 (rob, retire), (l1d, stores), (stores, l2)):
        s.link(a, b, key="wire.signal")
    s.drop(rename, scheduler, "wire.signal")
    for unit in units:
        s.drop(scheduler, unit, "wire.signal")
    s.drop(units[4], l1d, "wire.signal")
    return s.page


def soc() -> DiagramPage:
    s = Sheet("SoC")
    s.add("chip.soc", 40, 40, "SoC", 800, 470)
    s.add("chip.cluster", 70, 80, w=290, h=170)
    cores = [s.add("chip.cpu", 85 + 135 * i, 115, f"Núcleo {i}", h=50) for i in range(2)]
    l2 = s.add("chip.l2", 85, 195, w=255)
    gpu = s.add("chip.gpu", 390, 110, h=130)
    npu = s.add("chip.npu", 540, 110, h=130)
    isp = s.add("chip.isp", 690, 110, h=130)
    noc = s.add("chip.noc", 70, 290, w=740)
    low = [s.add(key, 70 + 125 * i, 380, w=110) for i, key in enumerate(
        ("chip.l3", "chip.memctl", "chip.pcie", "chip.usb", "chip.periph", "chip.security"))]
    dram = s.add("chip.hbm", 200, 550, "LPDDR5")
    for core in cores:
        s.drop(core, l2, "wire.data_bus")
    for block in (l2, gpu, npu, isp):
        s.drop(block, noc, "wire.data_bus")
    for block in low:
        s.drop(noc, block, "wire.data_bus")
    s.link(low[1], dram, None, 3, "wire.data_bus")
    return s.page


def die_shot() -> DiagramPage:
    s = Sheet("Die shot")
    s.add("die.full", 60, 60)
    s.add("die.scale", 560, 500, "2 mm")
    s.add("die.wafer", 740, 60)
    label = s.add("die.label", 740, 400, "Matriz de GPU", 140)
    anchor = s.add("die.highlight", 372, 132, "", 238, 170)
    s.link(label, anchor, key="die.callout")
    return s.page


def logic() -> DiagramPage:
    s = Sheet("Circuito lógico")
    s.add("gen.text", 80, 40, "<b>Somador completo</b>", 300, 30)
    a = s.add("log.input", 80, 100, "A")
    b = s.add("log.input", 80, 160, "B")
    c = s.add("log.input", 80, 240, "Cin")
    x1 = s.add("log.xor", 220, 100)
    x2 = s.add("log.xor", 420, 110)
    a1 = s.add("log.and", 420, 220)
    a2 = s.add("log.and", 420, 310)
    o1 = s.add("log.or", 580, 270)
    total = s.add("log.output", 720, 120, "S")
    carry = s.add("log.output", 720, 280, "Cout")
    for args in ((a, x1, 0, 0), (x1, x2, 2, 0), (c, a1, 0, 1), (a1, o1, 2, 0), (a2, o1, 2, 1), (x2, total, 2, 0),
                 (o1, carry, 2, 0)):
        s.link(*args)
    for source, target, a_pin, b_pin, x in ((b, x1, 0, 1, 180), (c, x2, 0, 1, 380), (x1, a1, 2, 0, 340),
                                            (a, a2, 0, 0, 160), (b, a2, 0, 1, 180)):
        (_, y0), (_, y1) = s.pin(source, a_pin), s.pin(target, b_pin)
        s.link(source, target, a_pin, b_pin, via=[(x, y0), (x, y1)])
        s.dots((x, y0))
    return s.page


def quantum_logic() -> DiagramPage:
    s = Sheet("Circuito lógico quântico")
    s.add("gen.text", 60, 30, "<b>Teletransporte quântico</b>", 300, 30)
    kets = [s.add(key, 60, 80 + 40 * i) for i, key in enumerate(("ql.ketpsi", "ql.ket0", "ql.ket0"))]
    h1 = s.add("ql.h", 150, 120)
    cx1 = s.add("ql.cnot", 230, 120)
    s.add("ql.barrier", 300, 80)
    cx2 = s.add("ql.cnot", 340, 80)
    h2 = s.add("ql.h", 420, 80)
    m0 = s.add("ql.measure", 500, 80)
    m1 = s.add("ql.measure", 500, 120)
    x = s.add("ql.x", 590, 160)
    z = s.add("ql.z", 670, 160)
    out = s.add("ql.out", 760, 160, "|ψ⟩")
    q = "ql.wire"
    for args in ((kets[0], cx2, 0, 0), (cx2, h2, 2, 0), (h2, m0, 1, 0), (kets[1], h1, 0, 0), (h1, cx1, 1, 0),
                 (cx1, cx2, 2, 1), (cx2, m1, 3, 0), (kets[2], cx1, 0, 1), (cx1, x, 3, 0), (x, z, 1, 0), (z, out, 1, 0)):
        s.link(*args, q)
    s.link(m1, x, 1, 2, "ql.cwire")
    s.link(m0, z, 1, 2, "ql.cwire")
    return s.page


def quantum_architecture() -> DiagramPage:
    s = Sheet("Arquitetura quântica")
    for i, (key, height) in enumerate((("qa.stage300k", 110), ("qa.stage4k", 110), ("qa.stage100mk", 110),
                                       ("qa.stage20mk", 230))):
        s.add(key, 60, 40 + 120 * i, w=760, h=height)
    host = s.add("qa.host", 120, 70, h=50)
    fpga = s.add("qa.fpga", 290, 70, h=50)
    awg = s.add("qa.awg", 460, 70, h=50)
    adc = s.add("qa.digitizer", 640, 70, h=50)
    att1 = s.add("qa.attenuator", 500, 185, turns=1)
    hemt = s.add("qa.amp", 680, 185, turns=3)
    att2 = s.add("qa.attenuator", 500, 305, turns=1)
    circ = s.add("qa.circulator", 670, 305, turns=3)
    ids = [[s.add("qa.data" if (i + j) % 2 == 0 else "qa.ancilla", 180 + 90 * i, 430 + 90 * j) for j in range(2)]
           for i in range(4)]
    res = s.add("qa.resonator", 580, 510)
    s.link(host, fpga, key="wire.data_bus")
    s.link(fpga, awg, key="wire.signal")
    s.link(adc, fpga, (0.5, 0), (0.5, 0), "wire.signal", via=[(700, 55), (350, 55)])
    s.link(awg, att1, None, 0, "qa.microwave")
    s.link(att1, att2, 1, 0, "qa.microwave")
    s.link(att2, ids[3][0], 1, None, "qa.microwave")
    s.link(res, circ, 1, 0, "qa.readout")
    s.link(circ, hemt, 1, 0, "qa.readout")
    s.link(hemt, adc, 1, None, "qa.readout")
    s.link(ids[3][1], res, None, 0, "qa.readout")
    for i in range(4):
        s.link(ids[i][0], ids[i][1], key="qa.link")
        if i < 3:
            s.link(ids[i][0], ids[i + 1][0], key="qa.link")
            s.link(ids[i][1], ids[i + 1][1], key="qa.link")
    return s.page


def main() -> None:
    pages = [schematic(), blocks(), layout(), interior(), cmos(), microarchitecture(), soc(), die_shot(), logic(),
             quantum_logic(), quantum_architecture()]
    target = ROOT / "samples" / "exemplo_circuitos.drawio"
    target.write_text(DrawioCodec().dumps(DiagramDocument(pages=pages)), encoding="utf-8", newline="\n")
    print(target)


if __name__ == "__main__":
    main()
