"""Diálogos: novo diagrama, exportar, editar texto, histórico de versões e atalhos."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from konektron.domain.repositories import Snapshot
from konektron.domain.uml_catalog import UmlCatalog
from konektron.ui.canvas.labels import plain_text, to_html
from konektron.ui.export import ExportFormat, ExportOptions
from konektron.ui.widgets.welcome import format_local

_ROLE = Qt.ItemDataRole.UserRole
REASONS = {"autosave": "Automática", "before_save": "Antes de salvar", "manual": "Manual"}


class NewDiagramDialog(QDialog):
    """Escolha entre os 14 diagramas da UML 2.2, MER, DER, DFD, BPMN, ontologia, circuitos, planta baixa e
    pacotes importados."""

    def __init__(self, catalog: UmlCatalog, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Novo diagrama")
        self.setMinimumSize(620, 460)
        self.list = QListWidget()
        self.list.setAccessibleName("Tipos de diagrama")
        group = ""
        for diagram_type in catalog.diagram_types():
            if diagram_type.group != group:
                group = diagram_type.group
                header = QListWidgetItem((group if "–" in group else f"Diagramas de {group}").upper())
                header.setFlags(Qt.ItemFlag.NoItemFlags)
                font = header.font()
                font.setBold(True)
                header.setFont(font)
                self.list.addItem(header)
            item = QListWidgetItem(f"   {diagram_type.title}")
            item.setData(_ROLE, diagram_type.key)
            item.setToolTip(diagram_type.description)
            self.list.addItem(item)
        self.description = QLabel()
        self.description.setWordWrap(True)
        self.description.setProperty("muted", True)
        self.list.currentItemChanged.connect(self._describe)
        self.list.itemDoubleClicked.connect(lambda _i: self.accept())
        self._catalog = catalog

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Criar diagrama")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setProperty("primary", True)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self._ok = buttons.button(QDialogButtonBox.StandardButton.Ok)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Escolha o tipo de diagrama. A paleta mostrará os elementos certos para ele."))
        body = QHBoxLayout()
        body.addWidget(self.list, 3)
        body.addWidget(self.description, 2)
        layout.addLayout(body, 1)
        layout.addWidget(buttons)
        for row in range(self.list.count()):
            if self.list.item(row).data(_ROLE):
                self.list.setCurrentRow(row)
                break

    def _describe(self, item: QListWidgetItem | None, _prev: QListWidgetItem | None = None) -> None:
        key = item.data(_ROLE) if item else None
        self._ok.setEnabled(bool(key))
        if not key:
            self.description.setText("")
            return
        diagram_type = self._catalog.diagram_type(str(key))
        categories = {c.key: c.title for c in self._catalog.categories()}
        palette = ", ".join(categories[c] for c in diagram_type.categories)
        self.description.setText(
            f"<h3>{diagram_type.title}</h3><p>{diagram_type.description}</p><p><b>Paleta:</b> {palette}</p>"
        )

    def selected_key(self) -> str | None:
        item = self.list.currentItem()
        key = item.data(_ROLE) if item else None
        return str(key) if key else None


class LabelDialog(QDialog):
    def __init__(self, label: str, is_html: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Editar texto")
        self.setMinimumSize(420, 240)
        self._original = label
        self._is_html = is_html
        self.editor = QPlainTextEdit(plain_text(label, is_html) if is_html else label)
        self.raw = QCheckBox("Editar HTML bruto")
        self.raw.setVisible(is_html)
        self.raw.toggled.connect(self._toggle_raw)
        hint = QLabel("Ctrl+Enter para salvar · Esc para cancelar")
        hint.setProperty("muted", True)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Salvar")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setProperty("primary", True)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        shortcut.activated.connect(self.accept)
        layout = QVBoxLayout(self)
        layout.addWidget(self.editor, 1)
        row = QHBoxLayout()
        row.addWidget(self.raw)
        row.addStretch(1)
        row.addWidget(hint)
        layout.addLayout(row)
        layout.addWidget(buttons)
        self.editor.setFocus()
        self.editor.selectAll()

    def _toggle_raw(self, raw: bool) -> None:
        current = self.editor.toPlainText()
        self.editor.setPlainText(to_html(current) if raw else plain_text(current, True))

    def value(self) -> str:
        text = self.editor.toPlainText()
        if self._is_html and not self.raw.isChecked():
            return to_html(text)
        return text


class HistoryDialog(QDialog):
    """Lista as versões guardadas no banco local e permite restaurar uma."""

    def __init__(self, snapshots: list[Snapshot], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Histórico de versões")
        self.setMinimumSize(560, 380)
        self.table = QTableWidget(len(snapshots), 3)
        self.table.setHorizontalHeaderLabels(["Data e hora", "Tipo", "Páginas"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        for row, snapshot in enumerate(snapshots):
            when = QTableWidgetItem(format_local(snapshot.created_at))
            when.setData(_ROLE, snapshot.id)
            self.table.setItem(row, 0, when)
            self.table.setItem(row, 1, QTableWidgetItem(REASONS.get(snapshot.reason, snapshot.reason)))
            self.table.setItem(row, 2, QTableWidgetItem(str(snapshot.page_count)))
        self.table.resizeColumnsToContents()
        self.table.doubleClicked.connect(lambda _i: self.accept())
        empty = QLabel("Ainda não há versões guardadas para este diagrama.\n"
                       "O app guarda uma versão antes de cada salvamento e a cada 2 minutos com alterações.")
        empty.setObjectName("EmptyState")
        empty.setWordWrap(True)
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self._ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self._ok.setText("Restaurar versão")
        self._ok.setProperty("primary", True)
        self._ok.setEnabled(False)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Fechar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.table.itemSelectionChanged.connect(lambda: self._ok.setEnabled(bool(self.table.selectedItems())))
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Ao restaurar, o conteúdo atual é substituído (você pode salvar depois)."))
        layout.addWidget(self.table if snapshots else empty, 1)
        layout.addWidget(buttons)

    def selected_id(self) -> int | None:
        items = self.table.selectedItems()
        if not items:
            return None
        value = self.table.item(items[0].row(), 0).data(_ROLE)
        return int(value) if value is not None else None


class ExportDialog(QDialog):
    """Formato, resolução, fundo e páginas da exportação."""

    def __init__(self, page_count: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Exportar diagrama")
        self.setMinimumWidth(420)
        self.format = QComboBox()
        for fmt in ExportFormat:
            self.format.addItem(fmt.label, fmt)
        self.scale = QComboBox()
        for scale, text in ((1, "1× (tamanho da tela)"), (2, "2× (recomendado)"), (3, "3×"), (4, "4× (impressão)")):
            self.scale.addItem(text, scale)
        self.scale.setCurrentIndex(1)
        self.transparent = QCheckBox("Fundo transparente")
        self.pages = QComboBox()
        self.pages.addItem("Página atual", False)
        self.pages.addItem(f"Todas as {page_count} páginas (um arquivo por página)", True)
        self.pages.setEnabled(page_count > 1)
        self.format.currentIndexChanged.connect(self._sync)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Exportar…")
        buttons.button(QDialogButtonBox.StandardButton.Ok).setProperty("primary", True)
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form = QFormLayout()
        form.setVerticalSpacing(12)
        form.addRow("Formato", self.format)
        form.addRow("Resolução", self.scale)
        form.addRow("Páginas", self.pages)
        form.addRow("", self.transparent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)
        layout.addLayout(form)
        layout.addWidget(buttons)
        self._sync()

    def _sync(self) -> None:
        fmt = ExportFormat(self.format.currentData())  # o Qt devolve o StrEnum como str
        self.scale.setEnabled(fmt is not ExportFormat.SVG)  # vetorial: não perde qualidade ao ampliar
        self.transparent.setEnabled(fmt.supports_transparency)

    def options(self) -> ExportOptions:
        fmt = ExportFormat(self.format.currentData())  # o Qt devolve o StrEnum como str
        return ExportOptions(fmt, int(self.scale.currentData()),
                             fmt.supports_transparency and self.transparent.isChecked())

    def all_pages(self) -> bool:
        return bool(self.pages.currentData())


SHORTCUTS = [
    ("Ctrl+N", "Novo diagrama"),
    ("Ctrl+O", "Abrir um ou vários arquivos"),
    ("Ctrl+I", "Importar um ou vários arquivos XML"),
    ("Ctrl+Shift+I", "Importar pacotes de elementos (XML)"),
    ("Ctrl+Tab / Ctrl+Shift+Tab", "Próximo diagrama / anterior"),
    ("Ctrl+W", "Fechar o diagrama atual"),
    ("Ctrl+S / Ctrl+Shift+S", "Salvar / Salvar como"),
    ("Ctrl+E", "Exportar como PNG, JPG, JPEG ou SVG"),
    ("Ctrl+R", "Girar símbolo 90°"),
    ("Ctrl+Z / Ctrl+Y", "Desfazer / Refazer"),
    ("Delete", "Excluir seleção"),
    ("Ctrl+D", "Duplicar"),
    ("Ctrl+A", "Selecionar tudo"),
    ("Ctrl+F", "Localizar elemento"),
    ("F2 / duplo clique", "Editar texto"),
    ("Ctrl+L", "Ligar e desligar o destaque de fluxo"),
    ("Esc", "Cancelar ligação / limpar seleção"),
    ("Ctrl + roda do mouse", "Zoom"),
    ("Ctrl+0 / Ctrl+1", "Ajustar à tela / 100%"),
    ("Espaço + arrastar, botão do meio", "Mover a área de desenho"),
    ("Shift ao redimensionar", "Manter proporção"),
    ("Ctrl+Shift+T", "Tema claro/escuro"),
]


class ShortcutsDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Atalhos de teclado")
        self.setMinimumSize(480, 460)
        table = QTableWidget(len(SHORTCUTS), 2)
        table.setHorizontalHeaderLabels(["Atalho", "Ação"])
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.horizontalHeader().setStretchLastSection(True)
        for row, (keys, action) in enumerate(SHORTCUTS):
            table.setItem(row, 0, QTableWidgetItem(keys))
            table.setItem(row, 1, QTableWidgetItem(action))
        table.resizeColumnsToContents()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(table)
        layout.addWidget(buttons)
