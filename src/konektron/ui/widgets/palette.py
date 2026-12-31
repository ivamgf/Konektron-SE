"""Paleta: pacotes por tipo de diagrama, categorias recolhíveis, busca, clique para adicionar e arrastar para a área."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QByteArray, QMimeData, QPoint, QSize, Qt, Signal
from PySide6.QtGui import QDrag, QIcon, QMouseEvent, QPaintEvent
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QGridLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from konektron.domain.uml_catalog import PaletteCategory, PaletteEntry, UmlCatalog
from konektron.ui.canvas.icon_render import render_entry_icon
from konektron.ui.canvas.scene import PALETTE_MIME
from konektron.ui.icons import asset_url

COLUMNS = 3
TILE_SIZE = QSize(86, 78)
ICON_SIZE = 38


class PaletteTile(QToolButton):
    activated = Signal(str)

    def __init__(self, entry: PaletteEntry, render: Callable[[PaletteEntry], QIcon],
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.entry = entry
        self._render = render
        self._icon_ready = False
        self.setObjectName("PaletteTile")
        self.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.setFixedSize(TILE_SIZE)
        metrics = self.fontMetrics()
        self.setText(metrics.elidedText(entry.title, Qt.TextElideMode.ElideRight, TILE_SIZE.width() - 10))
        hint = "Clique e depois clique na origem e no destino" if entry.is_edge else "Clique ou arraste para a área"
        self.setToolTip(f"<b>{entry.title}</b><br>{hint}")
        self.setAccessibleName(entry.title)
        self.setCheckable(entry.is_edge)
        self._press = QPoint()
        self.clicked.connect(lambda: self.activated.emit(self.entry.key))

    def reset_icon(self) -> None:
        self._icon_ready = False
        self.update()

    def ensure_icon(self) -> None:
        if not self._icon_ready:
            self._icon_ready = True
            self.setIcon(self._render(self.entry))

    def paintEvent(self, event: QPaintEvent) -> None:
        self.ensure_icon()  # só desenha o ícone quando o bloco aparece: são centenas de símbolos
        super().paintEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self._press = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if (
            not self.entry.is_edge
            and event.buttons() & Qt.MouseButton.LeftButton
            and (event.position().toPoint() - self._press).manhattanLength() >= QApplication.startDragDistance()
        ):
            mime = QMimeData()
            mime.setData(PALETTE_MIME, QByteArray(self.entry.key.encode("utf-8")))
            drag = QDrag(self)
            drag.setMimeData(mime)
            drag.setPixmap(self.icon().pixmap(ICON_SIZE + 12, ICON_SIZE + 12))
            self.setDown(False)
            drag.exec(Qt.DropAction.CopyAction)
            return
        super().mouseMoveEvent(event)


class CategorySection(QWidget):
    def __init__(self, category: PaletteCategory, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.category = category
        self.header = QToolButton(self)
        self.header.setObjectName("CategoryHeader")
        self.header.setIconSize(QSize(12, 12))
        self.header.setToolTip(category.title)
        self.header.setCheckable(True)
        self.header.setChecked(True)
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.header.toggled.connect(self.set_expanded)
        self.body = QWidget(self)
        self.grid = QGridLayout(self.body)
        self.grid.setContentsMargins(6, 0, 6, 8)
        self.grid.setSpacing(4)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.header)
        layout.addWidget(self.body)
        self.tiles: list[PaletteTile] = []
        self._update_header()

    def add_tile(self, tile: PaletteTile) -> None:
        index = len(self.tiles)
        self.tiles.append(tile)
        self.grid.addWidget(tile, index // COLUMNS, index % COLUMNS)

    def set_expanded(self, expanded: bool) -> None:
        self.header.blockSignals(True)
        self.header.setChecked(expanded)
        self.header.blockSignals(False)
        self.body.setVisible(expanded)
        self._update_header()

    def _update_header(self) -> None:
        self.header.setText(self.category.title)
        self.header.setIcon(QIcon(asset_url("chevron-gray.svg" if self.header.isChecked() else "chevron-right-gray.svg")))

    def apply_filter(self, keys: set[str] | None) -> bool:
        visible = [t for t in self.tiles if keys is None or t.entry.key in keys]
        for tile in self.tiles:
            self.grid.removeWidget(tile)
            tile.setVisible(tile in visible)
        for index, tile in enumerate(visible):
            self.grid.addWidget(tile, index // COLUMNS, index % COLUMNS)
        self.setVisible(bool(visible))
        return bool(visible)


class PaletteWidget(QWidget):
    entryActivated = Signal(str)

    def __init__(self, catalog: UmlCatalog, tokens: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Palette")
        self._catalog = catalog
        self._tokens = tokens
        self.search = QLineEdit(self)
        self.search.setPlaceholderText("Buscar elemento… (ex.: classe, NAND, ULA)")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        self.search.setAccessibleName("Buscar elemento na paleta")
        self.package = QComboBox(self)
        self.package.setAccessibleName("Pacote de elementos")
        self.package.setToolTip("Mostra só os elementos do tipo de diagrama escolhido")
        self.package.addItem("Todos os pacotes", ())
        group = ""
        for diagram in catalog.diagram_types():
            if diagram.group != group:
                group = diagram.group
                self.package.insertSeparator(self.package.count())
            self.package.addItem(diagram.title, diagram.categories)
        self.package.setMaxVisibleItems(24)
        self.package.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.package.currentIndexChanged.connect(self._on_package)
        self._empty = QLabel("Nenhum elemento encontrado.", self)
        self._empty.setObjectName("EmptyState")
        self._empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty.hide()

        container = QWidget()
        container.setObjectName("Palette")
        self._sections_layout = QVBoxLayout(container)
        self._sections_layout.setContentsMargins(0, 4, 0, 4)
        self._sections_layout.setSpacing(2)
        self.sections: dict[str, CategorySection] = {}
        self._tiles: list[PaletteTile] = []
        for category in catalog.categories():
            section = CategorySection(category, container)
            for entry in catalog.entries(category.key):
                tile = PaletteTile(entry, self._render_icon, section.body)
                tile.activated.connect(self._on_tile_activated)
                section.add_tile(tile)
                self._tiles.append(tile)
            self.sections[category.key] = section
            self._sections_layout.addWidget(section)
        self._sections_layout.addStretch(1)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(container)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 0)
        layout.setSpacing(6)
        layout.addWidget(self.package)
        layout.addWidget(self.search)
        layout.addWidget(self._empty)
        layout.addWidget(scroll, 1)
        self.setMinimumWidth(COLUMNS * (TILE_SIZE.width() + 4) + 36)

    def _render_icon(self, entry: PaletteEntry) -> QIcon:
        dark = self._tokens["surface"] != self._tokens["page_bg"]
        return QIcon(render_entry_icon(entry, self._catalog, ICON_SIZE * 2, self._tokens, card=dark))

    def set_tokens(self, tokens: dict[str, str]) -> None:
        self._tokens = tokens
        for tile in self._tiles:
            tile.reset_icon()

    def _on_tile_activated(self, key: str) -> None:
        self.entryActivated.emit(key)

    def set_connect_entry(self, key: str | None) -> None:
        """Marca a ligação escolhida enquanto o modo de conexão está ativo."""
        for tile in self._tiles:
            if tile.entry.is_edge:
                tile.blockSignals(True)
                tile.setChecked(tile.entry.key == key)
                tile.blockSignals(False)

    def focus_categories(self, keys: tuple[str, ...]) -> None:
        """Mostra o pacote do tipo de diagrama; os outros continuam em "Todos os pacotes"."""
        index = next((i for i in range(self.package.count()) if self.package.itemData(i) == keys), 0)
        self.package.setCurrentIndex(index)
        self._filter(self.search.text())
        for key, section in self.sections.items():
            section.set_expanded(key in keys)

    def _on_package(self, _index: int) -> None:
        package = self.package.currentData() or ()
        order = [*package, *(key for key in self.sections if key not in package)]
        for position, key in enumerate(order):  # o pacote escolhido aparece primeiro, na ordem dele
            self._sections_layout.insertWidget(position, self.sections[key])
        self._filter(self.search.text())
        for key in self.package.currentData() or ():
            self.sections[key].set_expanded(True)

    def expand_all(self) -> None:
        self.package.setCurrentIndex(0)
        for section in self.sections.values():
            section.set_expanded(True)

    def _filter(self, text: str) -> None:
        text = text.strip()
        keys = {e.key for e in self._catalog.search(text)} if text else None
        package = self.package.currentData() or ()
        any_visible = False
        for section in self.sections.values():
            visible = section.apply_filter(keys)
            if visible and not text and package and section.category.key not in package:
                section.hide()  # a busca procura em todos os pacotes
            any_visible = any_visible or visible
            if text and visible:
                section.set_expanded(True)
        self._empty.setVisible(not any_visible)
