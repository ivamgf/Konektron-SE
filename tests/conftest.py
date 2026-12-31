from __future__ import annotations

from pathlib import Path

import pytest

from konektron.domain.model import Cell, DiagramPage, Geometry
from konektron.domain.style import Style

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "samples"


def _v(page: DiagramPage, cell_id: str, x: float = 0, y: float = 0, parent: str = "1", style: str = "") -> Cell:
    cell = Cell(id=cell_id, parent_id=parent, value=cell_id, style=Style.parse(style), vertex=True,
                geometry=Geometry(x, y, 100, 40))
    page.add(cell)
    return cell


def _e(page: DiagramPage, cell_id: str, src: str | None, tgt: str | None) -> Cell:
    cell = Cell(id=cell_id, parent_id="1", edge=True, source_id=src, target_id=tgt,
                geometry=Geometry(relative=True))
    page.add(cell)
    return cell


@pytest.fixture
def chain_page() -> DiagramPage:
    """A → B → C, D → B, E isolado, e uma classe K com atributo k1 ligado a C."""
    page = DiagramPage.blank("teste")
    for i, name in enumerate("ABCDE"):
        _v(page, name, x=i * 150)
    _v(page, "K", 0, 200, style="swimlane;childLayout=stackLayout;startSize=26;")
    _v(page, "k1", 0, 26, parent="K", style="text;")
    _e(page, "ab", "A", "B")
    _e(page, "bc", "B", "C")
    _e(page, "db", "D", "B")
    _e(page, "k1c", "k1", "C")
    return page
