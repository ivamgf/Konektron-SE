"""Gera os ícones da paleta desenhando o próprio elemento com o mesmo motor da área de desenho."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter, QPixmap

from konektron.domain.model import DiagramPage, Point
from konektron.domain.uml_catalog import PaletteEntry, UmlCatalog
from konektron.ui.canvas.scene import DiagramScene


def render_entry_icon(entry: PaletteEntry, catalog: UmlCatalog, size: int, tokens: dict[str, str]) -> QPixmap:
    page = DiagramPage.blank("icone")
    page.model_attrs["grid"] = "0"
    if entry.is_edge:
        edge = catalog.create_edge(entry.key, page, None, None)
        edge.label = ""
        assert edge.geometry is not None
        edge.geometry.source_point = Point(0, 40)
        edge.geometry.target_point = Point(60, 0)
    else:
        cells = catalog.instantiate(entry.key, page, 0, 0)
        for cell in cells:
            if len(cell.label) > 2 or cell.style.get("verticalLabelPosition"):
                cell.label = ""

    scene = DiagramScene(tokens)
    scene.draw_background = False
    scene.set_page(page)
    if entry.is_edge:
        source = QRectF(-6, -6, 72, 52)
    else:
        bounds = page.bounds()
        source = QRectF(0, 0, 1, 1) if bounds is None else QRectF(bounds.x, bounds.y, bounds.width, bounds.height)
        source = source.adjusted(-2, -2, 2, 2)

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pad = 3
    scene.render(painter, QRectF(pad, pad, size - 2 * pad, size - 2 * pad), source,
                 Qt.AspectRatioMode.KeepAspectRatio)
    painter.end()
    scene.clear()
    scene.deleteLater()
    return pixmap
