"""Painel "Fluxo": lista o que entra, o que sai e o restante do fluxo do elemento selecionado."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QLabel, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from konektron.domain.flow import FlowLink, FlowMode, FlowResult
from konektron.ui.viewmodels.document_vm import DocumentViewModel

_ROLE_TARGET = Qt.ItemDataRole.UserRole


class FlowPanel(QWidget):
    focusRequested = Signal(str)
    animateToggled = Signal(bool)

    def __init__(self, vm: DocumentViewModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Surface")
        self.vm = vm
        self.title = QLabel("Fluxo de conexões")
        self.title.setObjectName("SectionTitle")
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setProperty("muted", True)

        self.enabled = QCheckBox("Destacar fluxo ao selecionar")
        self.enabled.setChecked(vm.flow_enabled)
        self.enabled.toggled.connect(vm.set_flow_enabled)
        self.mode = QComboBox()
        for mode in FlowMode:
            self.mode.addItem(mode.label, mode.value)
        self.mode.setCurrentIndex(self.mode.findData(vm.flow_mode.value))
        self.mode.activated.connect(lambda _i: vm.set_flow_mode(FlowMode(self.mode.currentData())))
        self.animate = QCheckBox("Animar a direção das setas")
        self.animate.setChecked(True)
        self.animate.toggled.connect(self.animateToggled.emit)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(True)
        self.tree.setIndentation(14)
        self.tree.itemActivated.connect(self._activate)
        self.tree.itemClicked.connect(self._activate)
        self.empty = QLabel("Selecione um elemento para ver\no fluxo de objetos conectados a ele.")
        self.empty.setObjectName("EmptyState")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        layout.addWidget(self.title)
        layout.addWidget(self.enabled)
        layout.addWidget(self.mode)
        layout.addWidget(self.animate)
        layout.addWidget(self.summary)
        layout.addWidget(self.empty)
        layout.addWidget(self.tree, 1)

        vm.flowChanged.connect(self.show_flow)
        self.show_flow(None)

    def sync_controls(self) -> None:
        self.enabled.blockSignals(True)
        self.enabled.setChecked(self.vm.flow_enabled)
        self.enabled.blockSignals(False)
        self.mode.blockSignals(True)
        self.mode.setCurrentIndex(self.mode.findData(self.vm.flow_mode.value))
        self.mode.blockSignals(False)

    def show_flow(self, result: object) -> None:
        self.tree.clear()
        if not isinstance(result, FlowResult):
            self.summary.setText("")
            self.empty.setText(
                "O destaque de fluxo está desligado." if not self.vm.flow_enabled
                else "Selecione um elemento para ver\no fluxo de objetos conectados a ele."
            )
            self.empty.show()
            self.tree.hide()
            return
        self.empty.hide()
        self.tree.show()
        focus_name = self.vm.describe(result.focus_unit)
        others = len(result.unit_ids) - 1
        self.summary.setText(
            f"<b>{focus_name}</b> — {others} elemento(s) conectado(s) e {len(result.edge_ids)} ligação(ões) "
            f"no modo “{self.vm.flow_mode.label.lower()}”."
        )
        incoming = result.incoming()
        outgoing = result.outgoing()
        rest = [link for link in result.links if link not in incoming and link not in outgoing]
        self._group(f"Entradas ({len(incoming)})", incoming, result, show="source")
        self._group(f"Saídas ({len(outgoing)})", outgoing, result, show="target")
        if rest:
            self._group(f"Restante do fluxo ({len(rest)})", tuple(rest), result, show="both")
        self.tree.expandAll()

    def _group(self, title: str, links: tuple[FlowLink, ...], result: FlowResult, show: str) -> None:
        group = QTreeWidgetItem([title])
        font = group.font(0)
        font.setBold(True)
        group.setFont(0, font)
        group.setFlags(Qt.ItemFlag.ItemIsEnabled)
        self.tree.addTopLevelItem(group)
        if not links:
            empty = QTreeWidgetItem(["nenhuma"])
            empty.setFlags(Qt.ItemFlag.ItemIsEnabled)
            group.addChild(empty)
            return
        for link in sorted(links, key=lambda l: (l.depth, self.vm.describe(l.source_unit))):
            relation = self.vm.text_of(link.edge_id).replace("\n", " ").strip()
            source = self.vm.describe(link.source_unit)
            target = self.vm.describe(link.target_unit)
            if show == "source":
                text, target_id = f"← {source}", link.source_unit
            elif show == "target":
                text, target_id = f"→ {target}", link.target_unit
            else:
                text, target_id = f"{source} → {target}", link.target_unit
            if relation:
                text += f"   ({relation})"
            item = QTreeWidgetItem([text])
            item.setData(0, _ROLE_TARGET, target_id or link.edge_id)
            item.setToolTip(0, f"{source} → {target}" + (f" · {relation}" if relation else ""))
            group.addChild(item)

    def _activate(self, item: QTreeWidgetItem, _column: int = 0) -> None:
        target = item.data(0, _ROLE_TARGET)
        if target:
            self.focusRequested.emit(str(target))
