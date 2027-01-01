"""Tela inicial: criar, abrir, exemplo e arquivos recentes (com estado vazio)."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from konektron.domain.repositories import RecentFile
from konektron.infrastructure.config import APP_DISPLAY_NAME
from konektron.ui.icons import brand_logo

LOGO_HEIGHT = 240
_ROLE_PATH = Qt.ItemDataRole.UserRole


class WelcomePage(QWidget):
    newRequested = Signal()
    openRequested = Signal()
    importRequested = Signal()
    sampleRequested = Signal()
    recentRequested = Signal(str)
    forgetRequested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Welcome")

        logo = QLabel()
        ratio = self.devicePixelRatioF()
        pixmap = brand_logo().scaledToHeight(round(LOGO_HEIGHT * ratio), Qt.TransformationMode.SmoothTransformation)
        pixmap.setDevicePixelRatio(ratio)
        logo.setPixmap(pixmap)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setAccessibleName("Konektron Engineering & Design")
        panel = QFrame()
        panel.setObjectName("BrandPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(24, 16, 24, 16)
        panel_layout.addWidget(logo)
        title = QLabel(APP_DISPLAY_NAME)
        title.setObjectName("HeroTitle")
        subtitle = QLabel(
            "UML 2.2, MER, DER, BPMN, DFD e ontologias. Circuitos eletrônicos, lógicos e quânticos, "
            "microprocessadores, SoC, layout e die shot. Planta baixa de imóveis. "
            "Tudo com o fluxo de conexões em destaque.")
        subtitle.setWordWrap(True)
        subtitle.setObjectName("HeroSubtitle")

        new_button = QPushButton("Novo diagrama")
        new_button.setProperty("primary", True)
        new_button.setToolTip("Ctrl+N")
        new_button.clicked.connect(self.newRequested)
        open_button = QPushButton("Abrir arquivos…")
        open_button.setToolTip("Ctrl+O — um ou vários .drawio, .xml ou .drawio.svg")
        open_button.clicked.connect(self.openRequested)
        import_button = QPushButton("Importar XML…")
        import_button.setToolTip("Ctrl+I — um ou vários arquivos XML do draw.io")
        import_button.clicked.connect(self.importRequested)
        sample_button = QPushButton("Abrir exemplo")
        sample_button.setToolTip("Diagrama de exemplo para testar o destaque de fluxo")
        sample_button.clicked.connect(self.sampleRequested)
        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addWidget(new_button)
        buttons.addWidget(open_button)
        buttons.addWidget(import_button)
        buttons.addWidget(sample_button)
        buttons.addStretch(1)

        tips = QLabel(
            "<b>Dicas</b><br>"
            "• Clique em um elemento para ver o fluxo de objetos ligados a ele; o resto fica apagado.<br>"
            "• Arraste formas da paleta à esquerda ou clique nelas para adicionar.<br>"
            "• Para ligar: escolha uma relação na paleta, clique na origem e depois no destino.<br>"
            "• Nos circuitos, o fio encosta no pino mais próximo do clique; Ctrl+R gira o símbolo.<br>"
            "• Abra vários arquivos de uma vez: selecione-os juntos ou arraste-os para a janela.<br>"
            "• Ctrl+E exporta em PNG, JPG, JPEG ou SVG.<br>"
            "• Duplo clique edita o texto. Ctrl+roda do mouse dá zoom; espaço + arrastar move a área."
        )
        tips.setWordWrap(True)
        tips.setProperty("muted", True)

        hero = QVBoxLayout()
        hero.setSpacing(12)
        hero.addWidget(panel)
        hero.addWidget(title)
        hero.addWidget(subtitle)
        hero.addSpacing(8)
        hero.addLayout(buttons)
        hero.addSpacing(16)
        hero.addWidget(tips)
        hero.addStretch(1)

        card = QFrame()
        card.setObjectName("Card")
        recent_title = QLabel("Arquivos recentes")
        recent_title.setObjectName("SectionTitle")
        recent_title.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.recent = QListWidget()
        self.recent.setAccessibleName("Arquivos recentes")
        self.recent.itemActivated.connect(self._open_item)
        self.recent.itemDoubleClicked.connect(self._open_item)
        self.empty = QLabel("Nenhum arquivo aberto ainda.\nOs arquivos que você abrir aparecem aqui.")
        self.empty.setObjectName("EmptyState")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        open_selected = QPushButton("Abrir")
        open_selected.clicked.connect(lambda: self._open_item(self.recent.currentItem()))
        self._forget = QPushButton("Remover da lista")
        self._forget.setEnabled(False)
        self._forget.clicked.connect(self._forget_item)
        self.recent.currentItemChanged.connect(lambda cur, _prev: self._forget.setEnabled(cur is not None))
        recent_buttons = QHBoxLayout()
        recent_buttons.addStretch(1)
        recent_buttons.addWidget(self._forget)
        recent_buttons.addWidget(open_selected)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.addWidget(recent_title)
        card_layout.addWidget(self.empty, 1)
        card_layout.addWidget(self.recent, 1)
        card_layout.addLayout(recent_buttons)
        card.setMinimumWidth(320)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(40, 32, 40, 32)
        layout.setSpacing(40)
        layout.addLayout(hero, 3)
        layout.addWidget(card, 2)

    def set_recent(self, files: list[RecentFile]) -> None:
        self.recent.clear()
        for file in files:
            when = file.last_opened_at.astimezone().strftime("%d/%m/%Y %H:%M")
            item = QListWidgetItem(f"{file.display_name}\n{file.path}  ·  {when}")
            item.setData(_ROLE_PATH, file.path)
            item.setToolTip(file.path)
            self.recent.addItem(item)
        has_items = bool(files)
        self.recent.setVisible(has_items)
        self.empty.setVisible(not has_items)

    def _open_item(self, item: QListWidgetItem | None) -> None:
        if item is not None:
            self.recentRequested.emit(str(item.data(_ROLE_PATH)))

    def _forget_item(self) -> None:
        item = self.recent.currentItem()
        if item is not None:
            self.forgetRequested.emit(str(item.data(_ROLE_PATH)))


def format_local(dt: datetime) -> str:
    return dt.astimezone().strftime("%d/%m/%Y %H:%M:%S")
