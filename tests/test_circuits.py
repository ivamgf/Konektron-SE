"""Pacotes de circuitos: stencils, pinos, rotação e catálogo."""

from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

from konektron.domain.circuit_catalog import CIRCUIT_DIAGRAMS, CIRCUIT_ENTRIES, LEVELS
from konektron.domain.exceptions import InvalidDiagramError
from konektron.domain.model import DiagramDocument, DiagramPage
from konektron.domain.stencil import build, decode, is_stencil, oriented, pins_of, rotated
from konektron.domain.style import Style
from konektron.domain.uml_catalog import UmlCatalog
from konektron.infrastructure.drawio_codec import DrawioCodec

catalog = UmlCatalog()


def test_stencil_round_trip() -> None:
    shape = build(60, 40, ["s M 0 20 L 60 20", "r 10 10 20 20", "t 30 20 9 center A&B <1>"])
    assert is_stencil(shape)
    root = ET.fromstring(decode(shape))
    assert (root.get("w"), root.get("h")) == ("60", "40")
    assert root.find("foreground/text").get("str") == "A&B <1>"


def test_invalid_stencils_are_rejected() -> None:
    with pytest.raises(InvalidDiagramError):
        decode("stencil(isto-nao-e-base64)")
    with pytest.raises(ValueError):
        build(10, 10, ["zz 1 2"])


@pytest.mark.parametrize("entry", CIRCUIT_ENTRIES, ids=lambda e: e.key)
def test_symbol_is_valid(entry) -> None:
    style = Style.parse(entry.style)
    for spec_style in (style, *(Style.parse(c.style) for c in entry.children)):
        if is_stencil(spec_style.shape):
            ET.fromstring(decode(spec_style.shape))
    assert all(0 <= x <= 1 and 0 <= y <= 1 for x, y in pins_of(style))
    if not entry.is_edge:
        assert entry.width > 0
        assert entry.height > 0 or entry.children


def test_every_design_level_has_a_package() -> None:
    titles = [d.title for d in CIRCUIT_DIAGRAMS if d.group == LEVELS]
    assert titles == ["Esquemático", "Diagrama de Blocos / Arquitetura", "Layout", "Interior de um CI",
                      "Porta Lógica CMOS", "Microarquitetura", "SoC – System on Chip", "Die shot"]
    for diagram in CIRCUIT_DIAGRAMS:
        assert all(catalog.entries(category) for category in diagram.categories)


def test_rotation_moves_pins_and_returns_to_start() -> None:
    style = Style.parse(catalog.get("ele.npn").style)
    assert oriented(0, 0.5, style) == (0, 0.5)  # base à esquerda
    once = rotated(style)
    assert oriented(0, 0.5, once) == pytest.approx((0.5, 0))  # girou 90°: base em cima
    assert once.get("labelPosition") == "right"
    back = rotated(rotated(rotated(once)))
    assert back.get("direction") is None
    assert back.get("verticalLabelPosition") == "bottom"
    assert back.get("labelPosition") is None


def test_symbols_survive_saving() -> None:
    page = DiagramPage.blank("Circuito")
    cell = catalog.instantiate("mic.cpu8", page, 10, 20)[0]
    codec = DrawioCodec()
    loaded = codec.loads(codec.dumps(DiagramDocument([page]))).pages[0].get(cell.id)
    assert loaded.style.shape == cell.style.shape
    assert len(pins_of(loaded.style)) == 16


def test_symbols_are_described_by_title() -> None:
    ground = Style.parse(catalog.get("ele.ground").style)
    assert catalog.shape_name(ground) == "Terra (GND)"
    assert catalog.shape_name(Style.parse("ellipse;html=1;")) == "ellipse"
    assert catalog.shape_name(Style.parse(f"shape={build(1, 1, ['r 0 0 1 1'])};")) == "símbolo personalizado"
