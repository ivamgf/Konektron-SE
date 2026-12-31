"""Exportação em PNG, JPG, JPEG e SVG, ligação por pinos e rotação."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage

from konektron.domain.model import DiagramDocument, DiagramPage
from konektron.domain.uml_catalog import UmlCatalog
from konektron.ui.canvas.scene import DiagramScene
from konektron.ui.export import ExportError, ExportFormat, ExportOptions, export_page, page_paths
from konektron.ui.theme.tokens import tokens_for
from konektron.ui.widgets.dialogs import ExportDialog

catalog = UmlCatalog()
TOKENS = tokens_for("light")


@pytest.fixture
def page() -> DiagramPage:
    page = DiagramPage.blank("Página")
    a = catalog.instantiate("log.nand", page, 0, 0)[0]
    b = catalog.instantiate("log.not", page, 200, 0)[0]
    catalog.create_edge("wire.wire", page, a.id, b.id)
    return page


@pytest.mark.parametrize("fmt", [ExportFormat.PNG, ExportFormat.JPG, ExportFormat.JPEG])
def test_raster_formats(qapp, page, tmp_path: Path, fmt: ExportFormat) -> None:
    small, large = tmp_path / f"a.{fmt}", tmp_path / f"b.{fmt}"
    export_page(page, small, ExportOptions(fmt, 1), TOKENS)
    export_page(page, large, ExportOptions(fmt, 2), TOKENS)
    signature = b"\x89PNG" if fmt is ExportFormat.PNG else b"\xff\xd8\xff"
    assert small.read_bytes().startswith(signature)
    one, two = QImage(str(small)), QImage(str(large))
    assert abs(two.width() - 2 * one.width()) <= 1
    assert one.pixelColor(1, 1).name() == "#ffffff"


def test_transparent_png(qapp, page, tmp_path: Path) -> None:
    target = tmp_path / "t.png"
    export_page(page, target, ExportOptions(ExportFormat.PNG, 1, True), TOKENS)
    assert QImage(str(target)).pixelColor(1, 1).alpha() == 0


def test_svg_is_vector(qapp, page, tmp_path: Path) -> None:
    target = tmp_path / "t.svg"
    export_page(page, target, ExportOptions(ExportFormat.SVG), TOKENS)
    root = ET.fromstring(target.read_text(encoding="utf-8"))
    assert root.tag.endswith("svg")
    assert root.findall(".//{*}path") or root.findall(".//{*}polyline")
    assert not root.findall(".//{*}image")


def test_empty_and_huge_pages_are_refused(qapp, page, tmp_path: Path) -> None:
    with pytest.raises(ExportError):
        export_page(DiagramPage.blank("vazia"), tmp_path / "x.png", ExportOptions(ExportFormat.PNG), TOKENS)
    catalog.instantiate("log.not", page, 60000, 0)
    with pytest.raises(ExportError):
        export_page(page, tmp_path / "x.png", ExportOptions(ExportFormat.PNG), TOKENS)
    assert not (tmp_path / "x.png").exists()


def test_page_file_names() -> None:
    names = [p.name for p in page_paths(Path("d/projeto.png"), ["Classes: loja", "A/B", ""])]
    assert names == ["projeto-1-Classes-loja.png", "projeto-2-A-B.png", "projeto-3.png"]


def test_export_dialog_options(qtbot) -> None:
    dialog = ExportDialog(1)
    qtbot.addWidget(dialog)
    dialog.transparent.setChecked(True)
    dialog.format.setCurrentIndex(dialog.format.findData(ExportFormat.JPEG))
    assert dialog.options() == ExportOptions(ExportFormat.JPEG, 2, False)
    assert not dialog.transparent.isEnabled()
    assert not dialog.all_pages()


def test_click_picks_nearest_pin_and_wire_reaches_it(qapp, page) -> None:
    from konektron.application.services import OpenedDocument
    from konektron.ui.viewmodels.document_vm import DocumentViewModel

    vm = DocumentViewModel(catalog)
    vm.load(OpenedDocument(document=DiagramDocument([page]), path=None, document_key="t"))
    current = vm.page
    assert current is not None
    gate, inverter = (c for c in current if c.vertex)
    scene = DiagramScene(TOKENS)
    scene.set_page(current)
    pin, point = scene.nearest_pin(scene.vertex_items[gate.id], QPointF(2, 28))
    assert pin == (0, 0.75)
    assert (point.x(), point.y()) == (0, 30)

    vm.begin_connect("wire.wire")
    vm.connect(inverter.id, gate.id, {"exitX": "1", "exitY": "0.5", "exitPerimeter": "0",
                                      "entryX": "0", "entryY": "0.75", "entryPerimeter": "0"})
    scene.set_page(vm.page)
    edge = [c for c in vm.page if c.edge][-1]
    route = scene.route_for(edge)
    assert (route[0].x(), route[0].y()) == (280, 20)
    assert (route[-1].x(), route[-1].y()) == (0, 30)
    assert all(a.x() == b.x() or a.y() == b.y() for a, b in zip(route, route[1:], strict=False))

    assert vm.can_rotate([gate.id])
    vm.rotate([gate.id])
    g = vm.cell(gate.id).geometry
    assert (g.x, g.y, g.width, g.height) == (20, -20, 40, 80)
    vm.undo_stack.undo()
    assert vm.cell(gate.id).geometry.width == 80
    vm.close_document()
