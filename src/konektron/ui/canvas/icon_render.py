"""Gera os ícones da paleta desenhando o próprio elemento com o mesmo motor da área de desenho."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap

from konektron.domain.model import DiagramPage, Point
from konektron.domain.stencil import is_stencil
from konektron.domain.uml_catalog import PaletteEntry, UmlCatalog
from konektron.ui.canvas.scene import DiagramScene


def render_entry_icon(entry: PaletteEntry, catalog: UmlCatalog, size: int, tokens: dict[str, str],
                      card: bool = False) -> QPixmap:
    """``card``: fundo branco arredondado, para os traços pretos aparecerem no tema escuro."""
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
        if entry.badge:
            main = cells[0]
            geometry = main.geometry
            assert geometry is not None
            if not is_stencil(main.style.get("shape")):
                geometry.width = geometry.height = 60.0  # blocos: ícone quadrado e legível
            side = max(geometry.width, geometry.height)
            size_px = side * (0.42 if len(entry.badge) <= 2 else 0.30)
            main.style = main.style.with_values({
                "fontSize": f"{size_px:.0f}", "align": "center", "verticalAlign": "middle", "fontStyle": "1",
                "spacingLeft": None, "spacingTop": None, "whiteSpace": None, "verticalLabelPosition": None})
            main.label = entry.badge
        for cell in cells[1:] if entry.badge else cells:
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
    if card:
        pad = 8
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(tokens["page_bg"]))
        painter.drawRoundedRect(QRectF(0, 0, size, size), 8, 8)
    scene.render(painter, QRectF(pad, pad, size - 2 * pad, size - 2 * pad), source,
                 Qt.AspectRatioMode.KeepAspectRatio)
    painter.end()
    scene.clear()
    scene.deleteLater()
    return pixmap
