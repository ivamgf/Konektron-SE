"""Painel de propriedades do elemento selecionado (texto, cores, tipo de ligação, posição)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from konektron.domain.layout import is_stack_container
from konektron.domain.model import Cell
from konektron.ui.canvas.labels import plain_text, to_html
from konektron.ui.viewmodels.document_vm import DocumentViewModel

ARROWS = [
    ("none", "Nenhuma"),
    ("classic", "Clássica"),
    ("block", "Triângulo"),
    ("open", "Aberta"),
    ("diamond", "Losango"),
    ("diamondThin", "Losango fino"),
    ("oval", "Círculo"),
    ("circlePlus", "Círculo com +"),
    ("cross", "Cruz"),
]


class ColorButton(QToolButton):
    """Amostra de cor com menu: escolher, sem cor, padrão."""

    colorChosen = Signal(object)  # str | None ("none")

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ColorButton")
        self._title = title
        self.setToolTip(title)
        self.setAccessibleName(title)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        menu = QMenu(self)
        menu.addAction("Escolher cor…", self._pick)
        menu.addAction("Sem cor", lambda: self.colorChosen.emit("none"))
        menu.addAction("Padrão", lambda: self.colorChosen.emit(None))
        self.setMenu(menu)
        self.clicked.connect(self._pick)
        self._value: str | None = None

    def set_value(self, value: str | None) -> None:
        self._value = value
        if value and value.lower() not in ("none", "default") and QColor(value).isValid():
            self.setStyleSheet(f"QToolButton#ColorButton {{ background: {value}; }}")
            self.setText("")
        else:
            self.setStyleSheet("")
            self.setText("∅" if value == "none" else "—")

    def _pick(self) -> None:
        initial = QColor(self._value) if self._value and QColor(self._value).isValid() else QColor("#FFFFFF")
        color = QColorDialog.getColor(initial, self, self._title)
        if color.isValid():
            self.colorChosen.emit(color.name().upper())


class InspectorPanel(QWidget):
    centerRequested = Signal(str)

    def __init__(self, vm: DocumentViewModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Surface")
        self.vm = vm
        self._cell: Cell | None = None
        self._ids: list[str] = []

        self.title = QLabel("Propriedades")
        self.title.setObjectName("SectionTitle")
        self.stack = QStackedWidget(self)
        self.stack.setObjectName("Surface")
        self.empty = QLabel("Selecione um elemento na área de desenho para editar as propriedades.")
        self.empty.setObjectName("EmptyState")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)
        self.form = self._build_form()
        self.multi = self._build_multi()
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self.form)
        self.stack.addWidget(self.multi)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(self.stack)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        layout.addWidget(self.title)
        layout.addWidget(scroll, 1)

        vm.selectionChanged.connect(self.refresh)
        vm.modelChanged.connect(lambda: self.refresh(vm.selection))
        self.refresh([])

    # ================================================================== construção
    def _label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("FormLabel")
        return label

    def _build_form(self) -> QWidget:
        w = QWidget()
        w.setObjectName("Surface")
        form = QFormLayout(w)
        form.setContentsMargins(0, 0, 0, 0)
        form.setVerticalSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.kind = QLabel()
        self.kind.setProperty("muted", True)
        form.addRow(self.kind)

        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Texto do elemento")
        self.text.setFixedHeight(84)
        self.text.setTabChangesFocus(True)
        self.html_raw = QCheckBox("Editar HTML bruto")
        self.html_raw.setToolTip("O draw.io guarda textos formatados em HTML.")
        self.html_raw.toggled.connect(lambda _c: self._load_text())
        apply_text = QPushButton("Aplicar texto")
        apply_text.setProperty("primary", True)
        apply_text.setToolTip("Ctrl+Enter")
        apply_text.clicked.connect(self._apply_text)
        shortcut = QShortcut(QKeySequence("Ctrl+Return"), self.text)
        shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self._apply_text)
        row = QHBoxLayout()
        row.addWidget(self.html_raw)
        row.addStretch(1)
        row.addWidget(apply_text)
        form.addRow(self._label("TEXTO"))
        form.addRow(self.text)
        form.addRow(row)

        # ---- ligação
        self.edge_box = QWidget()
        edge_form = QFormLayout(self.edge_box)
        edge_form.setContentsMargins(0, 0, 0, 0)
        edge_form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        self.edge_type = QComboBox()
        self.reload_edge_types()
        self.edge_type.activated.connect(self._apply_edge_type)
        self.start_arrow = QComboBox()
        self.end_arrow = QComboBox()
        for combo in (self.start_arrow, self.end_arrow):
            for key, title in ARROWS:
                combo.addItem(title, key)
        self.start_arrow.activated.connect(lambda _i: self._set({"startArrow": self.start_arrow.currentData()}))
        self.end_arrow.activated.connect(lambda _i: self._set({"endArrow": self.end_arrow.currentData()}))
        self.start_fill = QCheckBox("Preenchida")
        self.end_fill = QCheckBox("Preenchida")
        self.start_fill.toggled.connect(lambda c: self._set({"startFill": "1" if c else "0"}))
        self.end_fill.toggled.connect(lambda c: self._set({"endFill": "1" if c else "0"}))
        self.routing = QComboBox()
        self.routing.addItem("Reta", "")
        self.routing.addItem("Ortogonal (cotovelos)", "orthogonalEdgeStyle")
        self.routing.activated.connect(lambda _i: self._set({"edgeStyle": self.routing.currentData() or None}))
        reverse = QPushButton("⇄  Inverter direção")
        reverse.clicked.connect(lambda: self.vm.reverse_edges(self._ids))
        start_row = QHBoxLayout()
        start_row.addWidget(self.start_arrow, 1)
        start_row.addWidget(self.start_fill)
        end_row = QHBoxLayout()
        end_row.addWidget(self.end_arrow, 1)
        end_row.addWidget(self.end_fill)
        edge_form.addRow(self._label("RELACIONAMENTO"), self.edge_type)
        edge_form.addRow(self._label("PONTA INICIAL"), start_row)
        edge_form.addRow(self._label("PONTA FINAL"), end_row)
        edge_form.addRow(self._label("TRAÇADO"), self.routing)
        edge_form.addRow(reverse)
        form.addRow(self.edge_box)

        # ---- aparência
        self.fill = ColorButton("Cor de preenchimento")
        self.stroke = ColorButton("Cor da linha")
        self.font_color = ColorButton("Cor do texto")
        self.fill.colorChosen.connect(lambda v: self._set({"fillColor": v}))
        self.stroke.colorChosen.connect(lambda v: self._set({"strokeColor": v}))
        self.font_color.colorChosen.connect(lambda v: self._set({"fontColor": v}))
        colors = QHBoxLayout()
        for label, button in (("Fundo", self.fill), ("Linha", self.stroke), ("Texto", self.font_color)):
            colors.addWidget(QLabel(label))
            colors.addWidget(button)
            colors.addSpacing(6)
        colors.addStretch(1)
        form.addRow(self._label("CORES"))
        form.addRow(colors)

        self.font_size = QSpinBox()
        self.font_size.setRange(6, 96)
        self.font_size.setSuffix(" px")
        self.font_size.editingFinished.connect(lambda: self._set({"fontSize": str(self.font_size.value())}))
        self.bold = self._toggle("N", "Negrito (Ctrl+B)", 1)
        self.italic = self._toggle("I", "Itálico", 2)
        self.underline = self._toggle("S", "Sublinhado", 4)
        self.align = QComboBox()
        for key, title in (("left", "Esquerda"), ("center", "Centro"), ("right", "Direita")):
            self.align.addItem(title, key)
        self.align.activated.connect(lambda _i: self._set({"align": self.align.currentData()}))
        font_row = QHBoxLayout()
        font_row.addWidget(self.font_size)
        font_row.addWidget(self.bold)
        font_row.addWidget(self.italic)
        font_row.addWidget(self.underline)
        font_row.addWidget(self.align, 1)
        form.addRow(self._label("FONTE"))
        form.addRow(font_row)

        self.stroke_width = QDoubleSpinBox()
        self.stroke_width.setRange(0, 20)
        self.stroke_width.setSingleStep(0.5)
        self.stroke_width.editingFinished.connect(
            lambda: self._set({"strokeWidth": f"{self.stroke_width.value():g}"})
        )
        self.dashed = QCheckBox("Tracejada")
        self.dashed.toggled.connect(lambda c: self._set({"dashed": "1" if c else None}))
        self.rounded = QCheckBox("Cantos arredondados")
        self.rounded.toggled.connect(lambda c: self._set({"rounded": "1" if c else "0"}))
        line_row = QHBoxLayout()
        line_row.addWidget(self.stroke_width)
        line_row.addWidget(self.dashed)
        line_row.addStretch(1)
        form.addRow(self._label("LINHA"))
        form.addRow(line_row)
        form.addRow(self.rounded)

        # ---- classe
        self.class_box = QWidget()
        class_row = QHBoxLayout(self.class_box)
        class_row.setContentsMargins(0, 0, 0, 0)
        add_attr = QPushButton("+ Atributo")
        add_attr.clicked.connect(lambda: self._add_member(operation=False))
        add_op = QPushButton("+ Método")
        add_op.clicked.connect(lambda: self._add_member(operation=True))
        class_row.addWidget(add_attr)
        class_row.addWidget(add_op)
        class_row.addStretch(1)
        form.addRow(self.class_box)

        # ---- geometria
        self.geo_box = QWidget()
        geo = QGridLayout(self.geo_box)
        geo.setContentsMargins(0, 0, 0, 0)
        geo.setColumnStretch(1, 1)
        geo.setColumnStretch(3, 1)
        self.geo_fields: list[QDoubleSpinBox] = []
        for index, name in enumerate(("X", "Y", "L", "A")):
            spin = QDoubleSpinBox()
            spin.setRange(-100000, 100000)
            spin.setDecimals(0)
            spin.setToolTip({"X": "Posição X", "Y": "Posição Y", "L": "Largura", "A": "Altura"}[name])
            spin.editingFinished.connect(self._apply_geometry)
            geo.addWidget(QLabel(name), index // 2, index % 2 * 2)
            geo.addWidget(spin, index // 2, index % 2 * 2 + 1)
            self.geo_fields.append(spin)
        form.addRow(self._label("POSIÇÃO E TAMANHO"))
        form.addRow(self.geo_box)

        # ---- estilo avançado
        self.style_edit = QLineEdit()
        self.style_edit.setPlaceholderText("chave=valor;chave=valor;")
        self.style_edit.returnPressed.connect(self._apply_style_text)
        self.style_error = QLabel()
        self.style_error.setObjectName("FieldError")
        self.style_error.hide()
        form.addRow(self._label("ESTILO DRAW.IO (AVANÇADO)"))
        form.addRow(self.style_edit)
        form.addRow(self.style_error)

        actions = QHBoxLayout()
        center = QPushButton("Centralizar")
        center.clicked.connect(lambda: self._cell and self.centerRequested.emit(self._cell.id))
        delete = QPushButton("Excluir")
        delete.setProperty("danger", True)
        delete.setToolTip("Delete (pode desfazer com Ctrl+Z)")
        delete.clicked.connect(lambda: self.vm.delete(self._ids))
        actions.addWidget(center)
        actions.addStretch(1)
        actions.addWidget(delete)
        form.addRow(actions)
        for combo in (self.edge_type, self.start_arrow, self.end_arrow, self.routing, self.align):
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(6)
        return w

    def reload_edge_types(self) -> None:
        """Ligações do catálogo (muda ao importar pacotes)."""
        self.edge_type.clear()
        self.edge_type.addItem("— escolher —", "")
        for entry in self.vm.catalog.entries():
            if entry.is_edge:
                self.edge_type.addItem(entry.title, entry.key)

    def _build_multi(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        self.multi_title = QLabel()
        self.multi_title.setObjectName("SectionTitle")
        layout.addWidget(self.multi_title)
        colors = QHBoxLayout()
        fill = ColorButton("Cor de preenchimento")
        stroke = ColorButton("Cor da linha")
        fill.colorChosen.connect(lambda v: self._set({"fillColor": v}))
        stroke.colorChosen.connect(lambda v: self._set({"strokeColor": v}))
        colors.addWidget(QLabel("Fundo"))
        colors.addWidget(fill)
        colors.addWidget(QLabel("Linha"))
        colors.addWidget(stroke)
        colors.addStretch(1)
        layout.addLayout(colors)
        delete = QPushButton("Excluir selecionados")
        delete.setProperty("danger", True)
        delete.clicked.connect(lambda: self.vm.delete(self._ids))
        layout.addWidget(delete)
        layout.addStretch(1)
        return w

    def _toggle(self, text: str, tip: str, bit: int) -> QToolButton:
        button = QToolButton()
        button.setObjectName("FormToggle")
        button.setText(text)
        button.setCheckable(True)
        button.setToolTip(tip)
        button.setAccessibleName(tip)
        button.toggled.connect(lambda _c: self._apply_font_style())
        button.setProperty("bit", bit)
        return button

    # ================================================================== atualização
    def refresh(self, ids: list[str]) -> None:
        self._ids = list(ids)
        cells = [c for c in (self.vm.cell(i) for i in ids) if c is not None]
        self.style_error.hide()
        if not cells:
            self._cell = None
            self.title.setText("Propriedades")
            self.stack.setCurrentWidget(self.empty)
            return
        if len(cells) > 1:
            self._cell = None
            self.title.setText("Propriedades")
            self.multi_title.setText(f"{len(cells)} elementos selecionados")
            self.stack.setCurrentWidget(self.multi)
            return
        cell = cells[0]
        self._cell = cell
        page = self.vm.page
        parent = page.find(cell.parent_id) if page else None
        is_member = parent is not None and is_stack_container(parent)
        self.title.setText(self.vm.describe(cell.id) or "Elemento")
        self.kind.setText(
            "Ligação" if cell.edge else ("Membro de classe" if is_member else f"Forma: {self.vm.catalog.shape_name(cell.style)}")
        )
        inputs = self._all_inputs()
        for widget in inputs:
            widget.blockSignals(True)
        style = cell.style
        self._load_text()
        self.edge_box.setVisible(cell.edge)
        self.class_box.setVisible(is_stack_container(cell) or is_member)
        self.geo_box.setVisible(cell.vertex and cell.geometry is not None)
        self.rounded.setVisible(cell.vertex)
        self.fill.setVisible(cell.vertex)
        if cell.edge:
            self.edge_type.setCurrentIndex(0)
            _select_data(self.start_arrow, style.get("startArrow", "none"))
            _select_data(self.end_arrow, style.get("endArrow", "classic"))
            self.start_fill.setChecked(style.flag("startFill", True))
            self.end_fill.setChecked(style.flag("endFill", True))
            _select_data(self.routing, "orthogonalEdgeStyle" if style.get("edgeStyle") else "")
        self.fill.set_value(style.get("fillColor"))
        self.stroke.set_value(style.get("strokeColor"))
        self.font_color.set_value(style.get("fontColor"))
        self.font_size.setValue(int(style.float("fontSize", 12)))
        bits = int(style.float("fontStyle", 0))
        for button in (self.bold, self.italic, self.underline):
            button.setChecked(bool(bits & int(button.property("bit"))))
        _select_data(self.align, style.get("align") or "center")
        self.stroke_width.setValue(style.float("strokeWidth", 1.0))
        self.dashed.setChecked(style.flag("dashed"))
        self.rounded.setChecked(style.flag("rounded"))
        if cell.geometry is not None:
            g = cell.geometry
            for spin, value in zip(self.geo_fields, (g.x, g.y, g.width, g.height), strict=True):
                spin.setValue(value)
        self.style_edit.setText(style.to_string())
        for widget in inputs:
            widget.blockSignals(False)
        self.stack.setCurrentWidget(self.form)

    def _all_inputs(self) -> list[QWidget]:
        return [
            self.text, self.html_raw, self.edge_type, self.start_arrow, self.end_arrow, self.start_fill,
            self.end_fill, self.routing, self.font_size, self.bold, self.italic, self.underline, self.align,
            self.stroke_width, self.dashed, self.rounded, self.style_edit, *self.geo_fields,
        ]

    def _load_text(self) -> None:
        cell = self._cell
        if cell is None:
            return
        raw = self.html_raw.isChecked() or not cell.is_html
        self.html_raw.setVisible(cell.is_html)
        self.text.blockSignals(True)
        self.text.setPlainText(cell.label if raw else plain_text(cell.label, True))
        self.text.blockSignals(False)

    # ================================================================== ações
    def _add_member(self, *, operation: bool) -> None:
        if self._cell is not None:
            self.vm.add_member(self._cell.id, operation=operation)

    def _set(self, changes: dict[str, str | None]) -> None:
        if self._ids:
            self.vm.set_style_values(self._ids, changes)

    def _apply_text(self) -> None:
        cell = self._cell
        if cell is None:
            return
        text = self.text.toPlainText()
        if cell.is_html and not self.html_raw.isChecked():
            text = to_html(text)
        if text != cell.label:
            self.vm.set_label(cell.id, text)

    def _apply_font_style(self) -> None:
        bits = 0
        for button in (self.bold, self.italic, self.underline):
            if button.isChecked():
                bits |= int(button.property("bit"))
        self._set({"fontStyle": str(bits)})

    def _apply_edge_type(self, _index: int) -> None:
        key = self.edge_type.currentData()
        if key:
            self.vm.change_edge_type(self._ids, key)

    def _apply_geometry(self) -> None:
        cell = self._cell
        if cell is None or cell.geometry is None:
            return
        x, y, w, h = (s.value() for s in self.geo_fields)
        g = cell.geometry
        if (x, y, w, h) != (g.x, g.y, g.width, g.height):
            self.vm.set_geometry(cell.id, x, y, w, h)

    def _apply_style_text(self) -> None:
        cell = self._cell
        text = self.style_edit.text().strip()
        if cell is None:
            return
        if "\n" in text or "<" in text or ">" in text:
            self.style_error.setText("O estilo não pode conter quebras de linha nem os caracteres < >.")
            self.style_error.show()
            self.style_edit.setProperty("invalid", True)
            self.style_edit.style().polish(self.style_edit)
            return
        self.style_edit.setProperty("invalid", False)
        self.style_edit.style().polish(self.style_edit)
        self.style_error.hide()
        self.vm.set_style_text(cell.id, text)


def _select_data(combo: QComboBox, value: object) -> None:
    index = combo.findData(value)
    combo.setCurrentIndex(index if index >= 0 else 0)
