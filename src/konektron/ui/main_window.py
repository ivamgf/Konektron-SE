"""Janela principal do Konektron SE."""

from __future__ import annotations

import base64
import copy
import logging
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from PySide6.QtCore import QByteArray, QEvent, QMimeData, QObject, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QCloseEvent, QDragEnterEvent, QDropEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDockWidget,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QTabBar,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from konektron.application.services import (
    BackupService,
    DocumentService,
    HistoryService,
    OpenedDocument,
    PackageService,
    SettingsService,
)
from konektron.domain.catalog import PalettePackage
from konektron.domain.exceptions import KonektronError
from konektron.domain.flow import FlowMode, FlowResult
from konektron.domain.layout import is_stack_container
from konektron.domain.model import DiagramDocument
from konektron.domain.uml_catalog import UmlCatalog
from konektron.infrastructure.config import APP_DISPLAY_NAME, APP_FULL_NAME, APP_VERSION, AppConfig
from konektron.ui.canvas.scene import DiagramScene
from konektron.ui.canvas.view import DiagramView
from konektron.ui.export import ExportError, export_page, page_paths
from konektron.ui.icons import app_icon, themed_icon
from konektron.ui.theme.manager import ThemeManager
from konektron.ui.viewmodels.document_vm import DocumentSession, DocumentViewModel
from konektron.ui.widgets.dialogs import ExportDialog, HistoryDialog, LabelDialog, NewDiagramDialog, ShortcutsDialog
from konektron.ui.widgets.flow_panel import FlowPanel
from konektron.ui.widgets.inspector import InspectorPanel
from konektron.ui.widgets.palette import PaletteWidget
from konektron.ui.widgets.toast import Toast
from konektron.ui.widgets.welcome import WelcomePage
from konektron.ui.workers import run_async

log = logging.getLogger(__name__)
QUEUED = Qt.ConnectionType.QueuedConnection
AUTOSAVE_MS = 120_000
FILE_FILTER = "Diagramas draw.io (*.drawio *.xml *.dio *.svg);;Todos os arquivos (*)"
PACKAGE_FILTER = "Pacotes de elementos (*.xml)"
XML_FILTER = "Arquivos XML do draw.io (*.xml);;Diagramas draw.io (*.drawio *.xml *.dio *.svg)"


@dataclass(frozen=True, slots=True)
class AppContext:
    config: AppConfig
    documents: DocumentService
    history: HistoryService
    settings: SettingsService
    backup: BackupService
    catalog: UmlCatalog
    theme: ThemeManager
    packages: PackageService


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.vm = DocumentViewModel(ctx.catalog, self)
        self.vm.flow_mode = ctx.settings.flow_mode()
        self.vm.flow_enabled = ctx.settings.flow_enabled()
        self.setWindowIcon(app_icon())
        self.resize(1440, 900)
        self.setDockNestingEnabled(True)
        self.setAcceptDrops(True)  # arquivos arrastados do Explorer

        self.scene = DiagramScene(ctx.theme.tokens, self)
        self.view = DiagramView(self.scene)
        self.welcome = WelcomePage()
        self.palette = PaletteWidget(ctx.catalog, ctx.theme.tokens)
        self.inspector = InspectorPanel(self.vm)
        self.flow_panel = FlowPanel(self.vm)

        self._build_central()
        self._build_docks()
        self._build_actions()
        self._build_menus()
        self._build_toolbar()
        self._build_statusbar()
        self._panels: dict[QDockWidget, bool] | None = None  # visibilidade guardada na tela inicial
        self.toast = Toast(self.centralWidget())
        self._wire()
        self._restore_window()
        self._autosave = QTimer(self)
        self._autosave.setInterval(AUTOSAVE_MS)
        self._autosave.timeout.connect(self._autosave_snapshot)
        self._autosave.start()
        self._show_welcome()
        self._update_title()
        self._update_actions()

    # ================================================================== construção
    def _build_central(self) -> None:
        self.document_tabs = QTabBar()
        self.document_tabs.setObjectName("DocumentTabs")
        self.document_tabs.setAccessibleName("Diagramas abertos")
        self.document_tabs.setExpanding(False)
        self.document_tabs.setTabsClosable(True)
        self.document_tabs.setDrawBase(False)
        self.document_tabs.setElideMode(Qt.TextElideMode.ElideMiddle)

        self.page_tabs = QTabBar()
        self.page_tabs.setObjectName("PageTabs")
        self.page_tabs.setExpanding(False)
        self.page_tabs.setMovable(False)
        self.page_tabs.setDocumentMode(True)
        self.page_tabs.setDrawBase(False)
        self.page_tabs.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        add_page = self.add_page_button = QToolButton()
        add_page.setObjectName("AddPage")
        add_page.setToolTip("Nova página")
        add_page.setAccessibleName("Nova página")
        add_page.clicked.connect(lambda: self.vm.add_page())
        tabs_row = QHBoxLayout()
        tabs_row.setContentsMargins(4, 0, 4, 0)
        tabs_row.addWidget(self.page_tabs, 1)
        tabs_row.addWidget(add_page)
        tabs_host = QWidget()
        tabs_host.setObjectName("Surface")
        tabs_host.setLayout(tabs_row)

        self.canvas_hint = QLabel("Página vazia\nArraste elementos da paleta à esquerda ou clique neles para adicionar.",
                                  self.view.viewport())
        self.canvas_hint.setObjectName("EmptyState")
        self.canvas_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.canvas_hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.canvas_hint.hide()

        editor = QWidget()
        editor_layout = QVBoxLayout(editor)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        editor_layout.setSpacing(0)
        editor_layout.addWidget(self.document_tabs)
        editor_layout.addWidget(self.view, 1)
        editor_layout.addWidget(tabs_host)

        self.stack = QStackedWidget()
        self.welcome_scroll = QScrollArea()  # em janelas pequenas a tela inicial rola
        self.welcome_scroll.setWidgetResizable(True)
        self.welcome_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.welcome_scroll.setWidget(self.welcome)
        self.stack.addWidget(self.welcome_scroll)
        self.stack.addWidget(editor)
        self.editor = editor
        self.setCentralWidget(self.stack)

    def _build_docks(self) -> None:
        self.palette_dock = QDockWidget("Paleta de elementos", self)
        self.palette_dock.setObjectName("PaletteDock")
        self.palette_dock.setWidget(self.palette)
        self.palette_dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable
                                      | QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.palette_dock)

        self.side_tabs = QTabWidget()
        self.side_tabs.addTab(self.inspector, "Propriedades")
        self.side_tabs.addTab(self.flow_panel, "Fluxo")
        self.inspector_dock = QDockWidget("Detalhes", self)
        self.inspector_dock.setObjectName("InspectorDock")
        self.inspector_dock.setWidget(self.side_tabs)
        self.inspector_dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetMovable
                                        | QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.inspector_dock.setMinimumWidth(330)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.inspector_dock)

    def _act(self, text: str, slot: object, shortcut: str | QKeySequence.StandardKey | None = None,
             tip: str | None = None, checkable: bool = False) -> QAction:
        action = QAction(text, self)
        if shortcut is not None:
            action.setShortcut(QKeySequence(shortcut))
        if tip or shortcut:
            seq = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
            action.setToolTip(f"{tip or text}" + (f"  ({seq})" if seq else ""))
        action.setCheckable(checkable)
        if checkable:
            action.toggled.connect(slot)  # type: ignore[arg-type]
        else:
            action.triggered.connect(slot)  # type: ignore[arg-type]
        return action

    def _build_actions(self) -> None:
        vm = self.vm
        sel = lambda: list(vm.selection)  # noqa: E731
        self.a_new = self._act("Novo diagrama…", self.new_document, QKeySequence.StandardKey.New, "Novo diagrama (UML, dados, processos, ontologia, circuitos e planta baixa)")
        self.a_open = self._act("Abrir…", self.open_dialog, QKeySequence.StandardKey.Open, "Abrir um ou vários arquivos draw.io")
        self.a_import = self._act("Importar XML…", self.import_dialog, "Ctrl+I",
                                  "Importar um ou vários arquivos XML do draw.io")
        self.a_import_packages = self._act("Importar pacotes…", self.import_packages, "Ctrl+Shift+I",
                                           "Adicionar à paleta pacotes de elementos em XML")
        self.a_sample = self._act("Abrir exemplo", self.open_sample)
        self.a_save = self._act("Salvar", self.save, QKeySequence.StandardKey.Save)
        self.a_save_as = self._act("Salvar como…", self.save_as, "Ctrl+Shift+S")
        self.a_export = self._act("Exportar…", self.export_dialog, "Ctrl+E", "Exportar como PNG, JPG, JPEG ou SVG")
        self.a_history = self._act("Histórico de versões…", self.show_history, "Ctrl+H")
        self.a_snapshot = self._act("Guardar versão agora", self.manual_snapshot)
        self.a_backup = self._act("Fazer backup dos dados do app…", self.backup_database)
        self.a_close = self._act("Fechar diagrama", self.close_document, "Ctrl+W")
        self.a_next_doc = self._act("Próximo diagrama", lambda: self._step_document(1), "Ctrl+Tab")
        self.a_prev_doc = self._act("Diagrama anterior", lambda: self._step_document(-1), "Ctrl+Shift+Tab")
        self.a_quit = self._act("Sair", self.close, "Ctrl+Q")

        self.a_undo = vm.undo_group.createUndoAction(self, "Desfazer")
        self.a_undo.setShortcut(QKeySequence.StandardKey.Undo)
        self.a_redo = vm.undo_group.createRedoAction(self, "Refazer")
        self.a_redo.setShortcuts([QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")])
        self.a_delete = self._act("Excluir", lambda: vm.delete(sel()), QKeySequence.StandardKey.Delete)
        self.a_duplicate = self._act("Duplicar", lambda: vm.duplicate(sel()), "Ctrl+D")
        self.a_select_all = self._act("Selecionar tudo", vm.select_all, QKeySequence.StandardKey.SelectAll)
        self.a_edit_label = self._act("Editar texto", self.edit_selected_label, "F2")
        self.a_find = self._act("Localizar…", self.focus_search, QKeySequence.StandardKey.Find)
        self.a_front = self._act("Trazer para frente", lambda: vm.bring_to_front(sel()), "Ctrl+Shift+]")
        self.a_back = self._act("Enviar para trás", lambda: vm.send_to_back(sel()), "Ctrl+Shift+[")
        self.a_add_attr = self._act("Adicionar atributo", lambda: self._add_member(False))
        self.a_add_op = self._act("Adicionar método", lambda: self._add_member(True))
        self.a_reverse = self._act("Inverter direção da ligação", lambda: vm.reverse_edges(sel()))
        self.a_rotate = self._act("Girar 90°", lambda: vm.rotate(sel()), "Ctrl+R", "Girar símbolo 90°")
        self.a_escape = self._act("Cancelar", self.escape, "Esc")
        self.view.addAction(self.a_escape)
        self.a_escape.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)

        self.a_zoom_in = self._act("Aproximar", lambda: self.view.zoom_by(1.2), QKeySequence.StandardKey.ZoomIn)
        self.a_zoom_out = self._act("Afastar", lambda: self.view.zoom_by(1 / 1.2), QKeySequence.StandardKey.ZoomOut)
        self.a_zoom_reset = self._act("Tamanho real (100%)", lambda: self.view.set_zoom(1.0), "Ctrl+1")
        self.a_fit = self._act("Ajustar à tela", self.view.fit_content, "Ctrl+0")
        self.a_theme = self._act("Tema escuro", self._set_dark, "Ctrl+Shift+T", checkable=True)
        self.a_theme.setChecked(self.ctx.theme.theme == "dark")

        self.a_flow = self._act("Destacar fluxo", self._set_flow_enabled, "Ctrl+L",
                                "Destacar o fluxo do elemento selecionado", checkable=True)
        self.a_flow.setChecked(vm.flow_enabled)
        self.flow_group = QActionGroup(self)
        self.flow_actions: dict[FlowMode, QAction] = {}
        for mode in FlowMode:
            action = QAction(mode.label, self, checkable=True)
            action.setChecked(mode is vm.flow_mode)
            action.triggered.connect(lambda _c=False, m=mode: self._set_flow_mode(m))
            self.flow_group.addAction(action)
            self.flow_actions[mode] = action

        self.a_new_page = self._act("Nova página", lambda: vm.add_page())
        self.a_rename_page = self._act("Renomear página…", lambda: self.rename_page(vm.page_index))
        self.a_delete_page = self._act("Excluir página…", lambda: self.delete_page(vm.page_index))
        self.a_shortcuts = self._act("Atalhos de teclado", lambda: ShortcutsDialog(self).exec(), "F1")
        self.a_about = self._act("Sobre o Konektron SE", self.about)

    def _build_menus(self) -> None:
        bar = self.menuBar()
        m_file = bar.addMenu("&Arquivo")
        m_file.addActions([self.a_new, self.a_open, self.a_import, self.a_import_packages, self.a_sample])
        self.m_recent = m_file.addMenu("Abrir recente")
        m_file.addSeparator()
        m_file.addActions([self.a_save, self.a_save_as, self.a_export])
        m_file.addSeparator()
        m_file.addActions([self.a_history, self.a_snapshot, self.a_backup])
        m_file.addSeparator()
        m_file.addActions([self.a_close, self.a_quit])

        m_edit = bar.addMenu("&Editar")
        m_edit.addActions([self.a_undo, self.a_redo])
        m_edit.addSeparator()
        m_edit.addActions([self.a_edit_label, self.a_duplicate, self.a_delete, self.a_select_all, self.a_find])
        m_edit.addSeparator()
        m_edit.addActions([self.a_add_attr, self.a_add_op, self.a_reverse, self.a_rotate])
        m_edit.addSeparator()
        m_edit.addActions([self.a_front, self.a_back])

        m_view = bar.addMenu("E&xibir")
        m_view.addActions([self.a_zoom_in, self.a_zoom_out, self.a_zoom_reset, self.a_fit])
        m_view.addSeparator()
        m_view.addActions([self.a_next_doc, self.a_prev_doc])
        m_view.addSeparator()
        m_view.addAction(self.palette_dock.toggleViewAction())
        m_view.addAction(self.inspector_dock.toggleViewAction())
        m_view.addSeparator()
        m_view.addAction(self.a_theme)

        m_flow = bar.addMenu("&Fluxo")
        m_flow.addAction(self.a_flow)
        m_flow.addSeparator()
        m_flow.addActions(list(self.flow_actions.values()))

        m_page = bar.addMenu("&Página")
        m_page.addActions([self.a_new_page, self.a_rename_page, self.a_delete_page])

        m_help = bar.addMenu("A&juda")
        m_help.addActions([self.a_shortcuts, self.a_about])

    def _build_toolbar(self) -> None:
        tb = self.addToolBar("Principal")
        tb.setObjectName("MainToolbar")
        tb.setMovable(False)
        tb.setIconSize(QSize(18, 18))
        brand = QLabel()
        brand.setObjectName("AppMark")
        brand.setPixmap(app_icon().pixmap(QSize(26, 26)))
        title = QLabel(APP_DISPLAY_NAME)
        title.setObjectName("AppTitle")
        tb.addWidget(brand)
        tb.addWidget(title)
        for action, text in ((self.a_new, "Novo"), (self.a_open, "Abrir"), (self.a_save, "Salvar"),
                             (self.a_export, "Exportar"), (self.a_flow, "Destacar fluxo")):
            action.setIconText(f" {text}")  # o espaço afasta o texto do ícone
            if action is self.a_flow:
                continue
            tb.addAction(action)
        tb.addSeparator()
        tb.addActions([self.a_undo, self.a_redo])
        tb.addSeparator()
        tb.addActions([self.a_duplicate, self.a_delete])
        tb.addSeparator()
        tb.addAction(self.a_zoom_out)
        self.zoom_label = QLabel("100%")
        self.zoom_label.setMinimumWidth(48)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tb.addWidget(self.zoom_label)
        tb.addAction(self.a_zoom_in)
        tb.addAction(self.a_fit)
        tb.addSeparator()
        tb.addAction(self.a_flow)
        self.flow_combo = QComboBox()
        self.flow_combo.setToolTip("Como o fluxo é calculado a partir do elemento selecionado")
        for mode in FlowMode:
            self.flow_combo.addItem(mode.label, mode.value)
        self.flow_combo.setCurrentIndex(self.flow_combo.findData(self.vm.flow_mode.value))
        self.flow_combo.activated.connect(lambda _i: self._set_flow_mode(FlowMode(self.flow_combo.currentData())))
        tb.addWidget(self.flow_combo)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Localizar elemento (Ctrl+F)")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(240)
        self.search.setAccessibleName("Localizar elemento no diagrama")
        self.search.returnPressed.connect(self.find_next)
        self.a_palette = self.palette_dock.toggleViewAction()
        self.a_palette.setToolTip("Mostrar ou ocultar a paleta")
        self.a_details = self.inspector_dock.toggleViewAction()
        self.a_details.setToolTip("Mostrar ou ocultar os detalhes")
        # À direita do menu: libera espaço na barra principal. Sem a referência em self, o Python destrói a barra.
        corner = self.corner_bar = QWidget(self)
        corner.setObjectName("CornerBar")
        row = QHBoxLayout(corner)
        row.setContentsMargins(0, 3, 12, 3)
        row.setSpacing(2)
        row.addWidget(self.search)
        for action in (self.a_palette, self.a_details, self.a_theme):
            button = QToolButton()
            button.setDefaultAction(action)
            button.setAccessibleName(action.text())
            button.setIconSize(QSize(16, 16))
            row.addWidget(button)
        self.menuBar().setCornerWidget(corner, Qt.Corner.TopRightCorner)
        for action in (self.a_new, self.a_open, self.a_save, self.a_export, self.a_flow):
            button = tb.widgetForAction(action)
            if isinstance(button, QToolButton):
                button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._apply_icons()

    def _apply_icons(self) -> None:
        """Ícones do design system na cor do cabeçalho."""
        tokens = self.ctx.theme.tokens
        names = {
            self.a_new: "file-earmark-plus", self.a_open: "folder2-open", self.a_save: "save",
            self.a_export: "download", self.a_undo: "arrow-counterclockwise", self.a_redo: "arrow-clockwise",
            self.a_duplicate: "files", self.a_delete: "trash", self.a_zoom_out: "zoom-out",
            self.a_zoom_in: "zoom-in", self.a_fit: "aspect-ratio", self.a_flow: "share",
            self.a_palette: "layout-sidebar", self.a_details: "layout-sidebar-reverse",
            self.a_theme: "sun" if self.ctx.theme.theme == "dark" else "moon",
        }
        for action, name in names.items():
            action.setIcon(themed_icon(name, tokens["header_text"], tokens["header_disabled"]))
        self.add_page_button.setIcon(themed_icon("plus-lg", tokens["text_muted"], tokens["text_disabled"]))

    def _build_statusbar(self) -> None:
        status = self.statusBar()
        self.selection_label = QLabel("")
        self.db_label = QLabel(self.ctx.config.describe_database())
        self.db_label.setToolTip("Banco de dados local do Konektron SE")
        status.addWidget(self.selection_label, 1)
        status.addPermanentWidget(self.db_label)

    # ================================================================== ligações
    def _wire(self) -> None:
        vm, scene = self.vm, self.scene
        vm.modelChanged.connect(self._on_model_changed)
        vm.pagesChanged.connect(self._rebuild_page_tabs)
        vm.currentPageChanged.connect(self._on_page_changed)
        vm.selectionChanged.connect(self._on_vm_selection)
        vm.flowChanged.connect(self._on_flow)
        vm.dirtyChanged.connect(self._on_dirty_changed)
        vm.message.connect(lambda text, kind: self.toast.show_message(text, kind))
        vm.documentReplaced.connect(self._on_document_replaced)
        vm.sessionsChanged.connect(self._sync_document_tabs)
        vm.connectEntryChanged.connect(self._on_connect_entry)
        vm.undo_group.indexChanged.connect(lambda _i: self._update_actions())

        # Sinais que reconstroem a cena: sempre enfileirados (nunca durante o evento do item).
        scene.selectionIdsChanged.connect(self._on_scene_selection)
        scene.itemsMoved.connect(vm.move, QUEUED)
        scene.itemResized.connect(self._on_resized, QUEUED)
        scene.editLabelRequested.connect(self.edit_label, QUEUED)
        scene.connectRequested.connect(vm.connect, QUEUED)
        scene.connectModeChanged.connect(self._on_scene_connect_mode)
        scene.paletteDropped.connect(self._on_palette_drop, QUEUED)

        self.view.zoomChanged.connect(lambda z: self.zoom_label.setText(f"{round(z * 100)}%"))
        self.view.contextMenuRequested.connect(self._context_menu)
        self.palette.entryActivated.connect(self._on_palette_entry)
        self.inspector.centerRequested.connect(self.view.center_on_cell)
        self.flow_panel.focusRequested.connect(self._focus_cell)
        self.flow_panel.animateToggled.connect(scene.set_animate_flow)
        self.flow_panel.enabled.toggled.connect(lambda c: self.a_flow.setChecked(c))
        self.flow_panel.mode.activated.connect(
            lambda _i: self._set_flow_mode(FlowMode(self.flow_panel.mode.currentData()))
        )
        self.document_tabs.currentChanged.connect(self._on_document_tab_changed)
        self.document_tabs.tabCloseRequested.connect(self.close_document_at)
        self.page_tabs.currentChanged.connect(self._on_tab_changed)
        self.page_tabs.tabBarDoubleClicked.connect(self.rename_page)
        self.page_tabs.customContextMenuRequested.connect(self._page_context_menu)
        self.ctx.theme.themeChanged.connect(self._on_theme_changed)

        self.welcome.newRequested.connect(self.new_document)
        self.welcome.openRequested.connect(self.open_dialog)
        self.welcome.importRequested.connect(self.import_dialog)
        self.welcome.sampleRequested.connect(self.open_sample)
        self.welcome.recentRequested.connect(lambda p: self.open_path(Path(p)))
        self.welcome.forgetRequested.connect(self._forget_recent)
        self.view.viewport().installEventFilter(self)

    # ================================================================== reações do ViewModel
    def _on_model_changed(self) -> None:
        self.scene.set_page(self.vm.page, keep_selection=list(self.vm.selection))
        self.scene.apply_flow(self.vm.flow)
        self._update_canvas_hint()
        self._update_actions()

    def _on_dirty_changed(self, _dirty: bool) -> None:
        self._update_title()
        self._sync_document_tabs()
        self._update_actions()

    def _on_document_replaced(self) -> None:
        if self.vm.has_document:
            self.stack.setCurrentWidget(self.editor)
            self._show_panels()
            QTimer.singleShot(0, self.view.fit_content)
        else:
            self._show_welcome()
        self._update_title()
        self._update_actions()

    def _sync_document_tabs(self) -> None:
        tabs, sessions = self.document_tabs, self.vm.sessions
        tabs.blockSignals(True)
        while tabs.count() < len(sessions):
            tabs.addTab("")
        while tabs.count() > len(sessions):
            tabs.removeTab(tabs.count() - 1)
        for index, session in enumerate(sessions):
            name = session.display_name.replace("&", "&&")  # "&" sozinho viraria atalho
            tabs.setTabText(index, f"● {name}" if session.is_dirty else name)
            tabs.setTabToolTip(index, str(session.path or "Ainda não salvo"))
        if self.vm.session in sessions:
            tabs.setCurrentIndex(sessions.index(self.vm.session))
        tabs.blockSignals(False)
        for action in (self.a_next_doc, self.a_prev_doc):
            action.setEnabled(len(sessions) > 1)

    def _on_document_tab_changed(self, index: int) -> None:
        if 0 <= index < len(self.vm.sessions):
            self.vm.activate(self.vm.sessions[index])

    def _step_document(self, step: int) -> None:
        sessions = self.vm.sessions
        if len(sessions) > 1:
            self.vm.activate(sessions[(sessions.index(self.vm.session) + step) % len(sessions)])

    def _rebuild_page_tabs(self) -> None:
        self.page_tabs.blockSignals(True)
        while self.page_tabs.count():
            self.page_tabs.removeTab(0)
        if self.vm.document is not None:
            for page in self.vm.document.pages:
                self.page_tabs.addTab(page.name)
            self.page_tabs.setCurrentIndex(self.vm.page_index)
        self.page_tabs.blockSignals(False)

    def _on_page_changed(self, index: int) -> None:
        self.page_tabs.blockSignals(True)
        self.page_tabs.setCurrentIndex(index)
        self.page_tabs.blockSignals(False)
        QTimer.singleShot(0, self.view.fit_content)

    def _on_tab_changed(self, index: int) -> None:
        if index >= 0:
            self.vm.set_page_index(index)

    def _on_vm_selection(self, ids: list[str]) -> None:
        if self.scene.selected_ids() != ids:
            self.scene.select_ids(ids)
        if not ids:
            self.selection_label.setText("")
        elif len(ids) == 1:
            self.selection_label.setText(f"Selecionado: {self.vm.describe(ids[0])}")
        else:
            self.selection_label.setText(f"{len(ids)} elementos selecionados")
        self._update_actions()

    def _on_scene_selection(self, ids: list[str]) -> None:
        if ids != self.vm.selection:
            self.vm.select(ids)

    def _on_flow(self, result: object) -> None:
        self.scene.apply_flow(result if isinstance(result, FlowResult) else None)

    def _on_resized(self, cell_id: str, rect: QRectF) -> None:
        self.vm.resize(cell_id, rect.x(), rect.y(), rect.width(), rect.height())

    def _on_palette_drop(self, key: str, pos: QPointF) -> None:
        if not self.vm.has_document:
            return
        self.vm.add_entry(key, pos.x(), pos.y())

    def _on_palette_entry(self, key: str) -> None:
        if not self.vm.has_document:
            self.toast.show_message("Crie ou abra um diagrama antes de adicionar elementos.", "info")
            self.palette.set_connect_entry(None)
            return
        entry = self.ctx.catalog.get(key)
        if entry.is_edge:
            if self.vm.connect_entry is not None and self.vm.connect_entry.key == key:
                self.vm.cancel_connect()
            else:
                self.vm.begin_connect(key)
            return
        center = self.view.mapToScene(self.view.viewport().rect().center())
        offset = (len(self.vm.page or []) % 6) * 16
        self.vm.add_entry(key, center.x() + offset, center.y() + offset)

    def _on_connect_entry(self, entry: object) -> None:
        key = getattr(entry, "key", None)
        self.palette.set_connect_entry(key)
        if entry is None:
            self.scene.cancel_connect()
            self.view.set_connect_cursor(False)
            return
        self.scene.start_connect()
        self.view.set_connect_cursor(True)
        self.view.setFocus()
        self.toast.show_message(
            f"{getattr(entry, 'title', 'Ligação')}: clique na origem e depois no destino (Esc cancela).", "info"
        )

    def _on_scene_connect_mode(self, active: bool) -> None:
        if not active:
            self.view.set_connect_cursor(False)
            if self.vm.connect_entry is not None:
                QTimer.singleShot(0, self.vm.cancel_connect)

    def _on_theme_changed(self, theme: str) -> None:
        self.scene.set_tokens(self.ctx.theme.tokens)
        self.palette.set_tokens(self.ctx.theme.tokens)
        self._apply_icons()
        self.a_theme.blockSignals(True)
        self.a_theme.setChecked(theme == "dark")
        self.a_theme.blockSignals(False)

    # ================================================================== estado visual
    def _show_welcome(self) -> None:
        """Tela inicial sem os painéis (não há o que editar); eles voltam ao abrir um diagrama."""
        if self._panels is None:
            docks = (self.palette_dock, self.inspector_dock)
            self._panels = {dock: not dock.isHidden() for dock in docks}
            for dock in docks:
                dock.hide()
                dock.toggleViewAction().setEnabled(False)
        self.stack.setCurrentWidget(self.welcome_scroll)
        self.refresh_recent()

    def _show_panels(self) -> None:
        for dock, visible in (self._panels or {}).items():
            dock.setVisible(visible)
            dock.toggleViewAction().setEnabled(True)
        self._panels = None

    def _update_title(self) -> None:
        if not self.vm.has_document:
            self.setWindowTitle(f"{APP_DISPLAY_NAME} — {APP_FULL_NAME}")
            return
        mark = "● " if self.vm.is_dirty else ""
        self.setWindowTitle(f"{mark}{self.vm.display_name} — {APP_DISPLAY_NAME}")

    def _update_actions(self) -> None:
        has_doc = self.vm.has_document
        has_sel = bool(self.vm.selection)
        single = len(self.vm.selection) == 1
        for action in (self.a_save, self.a_save_as, self.a_export, self.a_history, self.a_snapshot, self.a_close,
                       self.a_select_all, self.a_find, self.a_zoom_in, self.a_zoom_out, self.a_zoom_reset,
                       self.a_fit, self.a_new_page, self.a_rename_page, self.a_delete_page):
            action.setEnabled(has_doc)
        for action in (self.a_delete, self.a_duplicate, self.a_front, self.a_back):
            action.setEnabled(has_doc and has_sel)
        self.a_edit_label.setEnabled(has_doc and single)
        cell = self.vm.cell(self.vm.selection[0]) if single else None
        page = self.vm.page
        is_class = False
        if cell is not None and page is not None:
            parent = page.find(cell.parent_id)
            is_class = is_stack_container(cell) or (parent is not None and is_stack_container(parent))
        self.a_add_attr.setEnabled(is_class)
        self.a_add_op.setEnabled(is_class)
        self.a_reverse.setEnabled(any(c is not None and c.edge for c in map(self.vm.cell, self.vm.selection)))
        self.a_rotate.setEnabled(has_doc and self.vm.can_rotate(self.vm.selection))
        self.a_delete_page.setEnabled(has_doc and self.vm.document is not None and len(self.vm.document.pages) > 1)
        self.a_backup.setEnabled(self.ctx.backup.available)

    def _update_canvas_hint(self) -> None:
        page = self.vm.page
        visible = page is not None and page.is_empty()
        self.canvas_hint.setVisible(visible)
        if visible:
            self.canvas_hint.resize(self.view.viewport().size())

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self.view.viewport() and event.type() == QEvent.Type.Resize:
            self.canvas_hint.resize(self.view.viewport().size())
        # A área de desenho recebe os próprios arrastes (paleta); arquivos são tratados aqui.
        if (watched is self.view.viewport() and isinstance(event, QDropEvent)
                and (files := self._dropped_files(event.mimeData()))):
            event.acceptProposedAction()
            if event.type() == QEvent.Type.Drop:
                self.open_paths(files)
            return True
        return super().eventFilter(watched, event)

    @staticmethod
    def _dropped_files(mime: QMimeData) -> list[Path]:
        return [Path(url.toLocalFile()) for url in mime.urls() if url.isLocalFile()]

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self._dropped_files(event.mimeData()):
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        files = self._dropped_files(event.mimeData())
        if files:
            event.acceptProposedAction()
            self.open_paths(files)

    # ================================================================== arquivo
    def maybe_save(self) -> bool:
        """Pergunta antes de descartar alterações. Retorna False se o usuário cancelar."""
        if not self.vm.is_dirty:
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Alterações não salvas")
        box.setText(f"Deseja salvar as alterações em “{self.vm.display_name}”?")
        box.setInformativeText("Se não salvar, as alterações feitas desde o último salvamento serão perdidas.")
        save = box.addButton("Salvar", QMessageBox.ButtonRole.AcceptRole)
        discard = box.addButton("Não salvar", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save:
            return self.save(synchronous=True)
        return clicked is discard

    def new_document(self) -> None:
        dialog = NewDiagramDialog(self.ctx.catalog, self)
        if dialog.exec() != NewDiagramDialog.DialogCode.Accepted:
            return
        key = dialog.selected_key()
        opened = self.ctx.documents.new_document(key)
        self.vm.load(opened)
        if key:
            self.palette.focus_categories(self.ctx.catalog.diagram_type(key).categories)
        self.toast.show_message("Diagrama criado. Arraste elementos da paleta para começar.", "success")

    def open_dialog(self) -> None:
        self._choose_files("Abrir diagramas draw.io", FILE_FILTER)

    def import_dialog(self) -> None:
        self._choose_files("Importar arquivos XML", XML_FILTER)

    def import_packages(self) -> None:
        """Adiciona à paleta os pacotes escolhidos; eles continuam disponíveis nas próximas vezes."""
        start = self.ctx.settings.get(SettingsService.LAST_DIR, str(Path.home()))
        names, _ = QFileDialog.getOpenFileNames(self, "Importar pacotes de elementos", start, PACKAGE_FILTER)
        if not names:
            return
        paths = [Path(name) for name in names]
        self.ctx.settings.set(SettingsService.LAST_DIR, str(paths[0].parent))
        imported: list[PalettePackage] = []
        failures: list[tuple[Path, Exception]] = []
        for path in paths:
            try:
                package = self.ctx.packages.read(path)
                if self.ctx.packages.is_installed(package) and not self._confirm_replace_package(package):
                    continue
                self.ctx.packages.install(package, path)
                imported.append(package)
            except (KonektronError, OSError) as exc:
                log.warning("Não foi possível importar o pacote %s", path, exc_info=True)
                failures.append((path, exc))
        if imported:
            self._show_imported(imported)
        if failures:
            self._report_failures("Não foi possível importar", failures)

    def _show_imported(self, packages: list[PalettePackage]) -> None:
        self.vm.cancel_connect()  # a ligação escolhida pode ter sido substituída
        self.palette.reload()
        self.inspector.reload_edge_types()
        if self.vm.has_document:
            self.palette.focus_categories(packages[-1].diagram.categories)
        if len(packages) == 1:
            package = packages[0]
            text = f"Pacote “{package.diagram.title}” importado ({len(package.entries)} elementos)."
        else:
            text = f"{len(packages)} pacotes importados."
        self.toast.show_message(text, "success")

    def _confirm_replace_package(self, package: PalettePackage) -> bool:
        answer = QMessageBox.question(
            self, "Substituir pacote",
            f"O pacote “{package.diagram.title}” ({package.id}) já foi importado. Substituir pela versão do arquivo?"
            "\n\nOs diagramas que já usam os elementos não mudam.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def _choose_files(self, title: str, file_filter: str) -> None:
        start = self.ctx.settings.get(SettingsService.LAST_DIR, str(Path.home()))
        paths, _ = QFileDialog.getOpenFileNames(self, title, start, file_filter)
        if paths:
            self.open_paths([Path(p) for p in paths])

    def open_path(self, path: Path) -> None:
        self.open_paths([path])

    def open_paths(self, paths: list[Path]) -> None:
        """Abre cada arquivo em uma aba; os que já estão abertos são apenas mostrados."""
        paths = list(dict.fromkeys(path.resolve() for path in paths))
        pending = [path for path in paths if self.vm.session_for(path) is None]
        if not pending:
            if paths:
                self._show_path(paths[0])
            return
        label = pending[0].name if len(pending) == 1 else f"{len(pending)} arquivos"
        self.statusBar().showMessage(f"Abrindo {label}…")
        self.ctx.settings.set(SettingsService.LAST_DIR, str(pending[0].parent))

        def done(result: tuple[list[OpenedDocument], list[tuple[Path, Exception]]]) -> None:
            opened, failures = result
            self.statusBar().clearMessage()
            for item in opened:
                # Pode ter sido aberto por outro pedido enquanto este lia os arquivos.
                if item.path is not None and self.vm.session_for(item.path) is None:
                    self.vm.load(item, activate=False)
            if opened:
                self.palette.show_all_packages()
                self._show_path(opened[0].path)
                self._announce_opened(opened)
            self.refresh_recent()
            if failures:
                self._report_failures("Não foi possível abrir", failures)

        def failed(error: BaseException) -> None:
            self.statusBar().clearMessage()
            QMessageBox.warning(self, "Não foi possível abrir", f"{label}\n\n{error}")

        run_async(lambda: self.ctx.documents.open_many(pending), done, failed)

    def _show_path(self, path: Path | None) -> None:
        session = self.vm.session_for(path) if path is not None else None
        if session is not None:
            self.vm.activate(session)

    def _announce_opened(self, opened: list[OpenedDocument]) -> None:
        if len(opened) > 1:
            self.toast.show_message(f"{len(opened)} arquivos abertos, um em cada aba.", "success")
            return
        item = opened[0]
        pages = len(item.document.pages)
        name = item.path.name if item.path else ""
        self.toast.show_message(f"{name} aberto ({pages} página{'s' if pages > 1 else ''}).", "success")
        if item.read_only_format:
            self.toast.show_message("Arquivo .svg: ao salvar, será criado um .drawio.", "info", 4000)

    def _report_failures(self, title: str, failures: list[tuple[Path, Exception]]) -> None:
        lines = [f"{path.name}: {'arquivo não encontrado.' if isinstance(error, FileNotFoundError) else error}"
                 for path, error in failures[:10]]
        if len(failures) > 10:
            lines.append(f"… e mais {len(failures) - 10}.")
        QMessageBox.warning(self, title, "\n\n".join(lines))

    def open_sample(self) -> None:
        text = resources.files("konektron.assets").joinpath("exemplo_konektron.drawio").read_text(encoding="utf-8")
        self.vm.load(self.ctx.documents.from_text(text))
        self.palette.show_all_packages()
        self.toast.show_message("Exemplo aberto. Clique em uma classe para ver o fluxo de conexões.", "success", 4500)

    def save(self, synchronous: bool = False) -> bool:
        if not self.vm.has_document:
            return False
        if self.vm.path is None or self.vm.read_only_format:
            return self.save_as(synchronous=synchronous)
        return self._save_to(self.vm.path, synchronous)

    def save_as(self, synchronous: bool = False) -> bool:
        if not self.vm.has_document:
            return False
        start_dir = self.ctx.settings.get(SettingsService.LAST_DIR, str(Path.home()))
        name = self.vm.path.name if self.vm.path else "diagrama.drawio"
        if name.lower().endswith(".svg"):
            name = name[:-4] if name.lower().endswith(".drawio.svg") else name[:-4] + ".drawio"
        path_str, _ = QFileDialog.getSaveFileName(self, "Salvar diagrama", str(Path(start_dir) / name),
                                                  "Diagrama draw.io (*.drawio);;XML draw.io (*.xml)")
        if not path_str:
            return False
        path = Path(path_str)
        if path.suffix.lower() not in (".drawio", ".xml"):
            path = path.with_suffix(path.suffix + ".drawio") if path.suffix else path.with_suffix(".drawio")
        if self.vm.session_for(path) not in (None, self.vm.session):
            QMessageBox.warning(self, "Arquivo aberto em outra aba",
                                f"{path.name} está aberto em outra aba. Feche-a ou escolha outro nome.")
            return False
        self.ctx.settings.set(SettingsService.LAST_DIR, str(path.parent))
        return self._save_to(path, synchronous)

    def _save_to(self, path: Path, synchronous: bool) -> bool:
        session = self.vm.session  # o usuário pode trocar de aba durante o salvamento
        document = copy.deepcopy(session.document)
        assert document is not None
        key = session.document_key
        undo_index = session.undo_stack.index()

        def done(new_key: str) -> None:
            self.vm.mark_saved(path, new_key, session, clean=session.undo_stack.index() == undo_index)
            self._update_title()
            self.refresh_recent()
            self.toast.show_message(f"Salvo em {path.name}", "success")

        def failed(error: BaseException) -> None:
            QMessageBox.critical(self, "Erro ao salvar", f"Não foi possível salvar {path.name}.\n\n{error}")

        if synchronous:  # usado ao fechar: precisa terminar antes de seguir
            try:
                done(self.ctx.documents.save(document, path, key))
                return True
            except Exception as exc:  # noqa: BLE001
                failed(exc)
                return False
        run_async(lambda: self.ctx.documents.save(document, path, key), done, failed)
        return True

    def export_dialog(self) -> None:
        document = self.vm.document
        if document is None or self.vm.page is None:
            return
        dialog = ExportDialog(len(document.pages), self)
        if dialog.exec() != ExportDialog.DialogCode.Accepted:
            return
        options, all_pages = dialog.options(), dialog.all_pages()
        extension = options.format.value
        name = self.vm.display_name
        for suffix in (".svg", ".drawio", ".xml", ".dio"):
            name = name.removesuffix(suffix)
        start = Path(self.ctx.settings.get(SettingsService.LAST_DIR, str(Path.home()))) / f"{name}.{extension}"
        path_str, _ = QFileDialog.getSaveFileName(self, "Exportar diagrama", str(start),
                                                  f"{options.format.label} (*.{extension})")
        if not path_str:
            return
        path = Path(path_str)
        if path.suffix.lower() != f".{extension}":
            path = path.with_name(f"{path.name}.{extension}")
            if path.exists() and not self._confirm_overwrite([path]):
                return
        targets = [(path, self.vm.page)]
        if all_pages:
            pages = [page for page in document.pages if not page.is_empty()]
            targets = list(zip(page_paths(path, [p.name for p in pages]), pages, strict=True))
            existing = [target for target, _page in targets if target.exists()]
            if existing and not self._confirm_overwrite(existing):
                return
        self.ctx.settings.set(SettingsService.LAST_DIR, str(path.parent))
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for target, page in targets:
                export_page(page, target, options, self.ctx.theme.tokens)
        except (ExportError, OSError) as exc:
            log.warning("Falha ao exportar: %s", exc)
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "Não foi possível exportar", str(exc))
            return
        QApplication.restoreOverrideCursor()
        if not targets:
            self.toast.show_message("Todas as páginas estão vazias: não há o que exportar.", "info")
        elif len(targets) == 1:
            self.toast.show_message(f"Exportado: {targets[0][0].name}", "success")
        else:
            self.toast.show_message(f"{len(targets)} páginas exportadas em {path.parent}", "success")

    def _confirm_overwrite(self, paths: list[Path]) -> bool:
        names = "\n".join(p.name for p in paths[:8]) + ("\n…" if len(paths) > 8 else "")
        answer = QMessageBox.question(
            self, "Substituir arquivos", f"Estes arquivos já existem e serão substituídos:\n\n{names}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def close_document(self) -> None:
        if self.maybe_save():
            self.vm.close_document()

    def close_document_at(self, index: int) -> None:
        """Fecha a aba indicada e volta para a que estava em uso."""
        if not 0 <= index < len(self.vm.sessions):
            return
        previous, target = self.vm.session, self.vm.sessions[index]
        self.vm.activate(target)
        self.close_document()
        if target not in self.vm.sessions:
            self.vm.activate(previous)

    def _maybe_save_all(self) -> bool:
        for session in list(self.vm.sessions):
            if session.is_dirty:
                self.vm.activate(session)  # mostra o diagrama a que a pergunta se refere
                if not self.maybe_save():
                    return False
        return True

    def refresh_recent(self) -> None:
        def done(files: list) -> None:  # type: ignore[type-arg]
            self.welcome.set_recent(files)
            self.m_recent.clear()
            for file in files:
                action = self.m_recent.addAction(file.display_name)
                action.setToolTip(file.path)
                action.triggered.connect(lambda _c=False, p=file.path: self.open_path(Path(p)))
            self.m_recent.setEnabled(bool(files))

        run_async(self.ctx.documents.recent_files, done,
                  lambda e: self.toast.show_message(f"Não foi possível ler os recentes: {e}", "error"))

    def _forget_recent(self, path: str) -> None:
        run_async(lambda: self.ctx.documents.forget_recent(path), lambda _r: self.refresh_recent())

    # ================================================================== histórico e backup
    def _autosave_snapshot(self) -> None:
        for session in self.vm.sessions:
            if not session.is_dirty or session.document is None:
                continue
            document = copy.deepcopy(session.document)
            run_async(lambda doc=document, key=session.document_key: self.ctx.history.snapshot(doc, key, "autosave"),
                      lambda _id: self.statusBar().showMessage("Versão automática guardada no histórico.", 3000))

    def manual_snapshot(self) -> None:
        if self.vm.document is None:
            return
        document = copy.deepcopy(self.vm.document)
        key = self.vm.document_key
        run_async(lambda: self.ctx.history.snapshot(document, key, "manual"),
                  lambda _id: self.toast.show_message("Versão guardada no histórico.", "success"),
                  lambda e: self.toast.show_message(f"Falha ao guardar versão: {e}", "error"))

    def show_history(self) -> None:
        session = self.vm.session
        key = session.document_key

        def done(snapshots: list) -> None:  # type: ignore[type-arg]
            dialog = HistoryDialog(snapshots, self)
            if dialog.exec() != HistoryDialog.DialogCode.Accepted:
                return
            snapshot_id = dialog.selected_id()
            if snapshot_id is None:
                return
            run_async(lambda: self.ctx.history.restore(snapshot_id),
                      lambda document: self._restore_document(document, session),
                      lambda e: self.toast.show_message(f"Falha ao restaurar: {e}", "error"))

        run_async(lambda: self.ctx.history.list(key), done)

    def _restore_document(self, document: DiagramDocument, session: DocumentSession) -> None:
        if session not in self.vm.sessions:  # a aba foi fechada enquanto a versão era lida
            return
        self.vm.activate(session)
        self.vm.replace_content(document)
        self.toast.show_message("Versão restaurada. Salve para manter no arquivo.", "success")

    def backup_database(self) -> None:
        default = Path.home() / "konektron-backup.db"
        path_str, _ = QFileDialog.getSaveFileName(self, "Backup dos dados do app", str(default),
                                                  "Banco SQLite (*.db)")
        if not path_str:
            return
        run_async(lambda: self.ctx.backup.backup(Path(path_str)),
                  lambda p: self.toast.show_message(f"Backup criado: {p}", "success"),
                  lambda e: QMessageBox.warning(self, "Backup", str(e)))

    # ================================================================== edição
    def edit_selected_label(self) -> None:
        if len(self.vm.selection) == 1:
            self.edit_label(self.vm.selection[0])

    def edit_label(self, cell_id: str) -> None:
        cell = self.vm.cell(cell_id)
        if cell is None:
            return
        page = self.vm.page
        if cell.style.shape == "line" and page is not None:
            return
        dialog = LabelDialog(cell.label, cell.is_html, self)
        if dialog.exec() == LabelDialog.DialogCode.Accepted:
            value = dialog.value()
            if value != cell.label:
                self.vm.set_label(cell_id, value)

    def _add_member(self, operation: bool) -> None:
        if len(self.vm.selection) == 1:
            self.vm.add_member(self.vm.selection[0], operation=operation)

    def escape(self) -> None:
        if self.vm.connect_entry is not None or self.scene.connect_active:
            self.vm.cancel_connect()
            self.scene.cancel_connect()
        else:
            self.vm.select([])

    def focus_search(self) -> None:
        self.search.setFocus()
        self.search.selectAll()

    def find_next(self) -> None:
        matches = self.vm.find(self.search.text())
        if not matches:
            self.toast.show_message("Nenhum elemento encontrado.", "info")
            return
        current = self.vm.selection[0] if self.vm.selection else None
        index = (matches.index(current) + 1) % len(matches) if current in matches else 0
        self._focus_cell(matches[index])
        self.statusBar().showMessage(f"Resultado {index + 1} de {len(matches)}", 3000)

    def _focus_cell(self, cell_id: str) -> None:
        self.vm.select([cell_id])
        self.view.center_on_cell(cell_id)

    # ================================================================== fluxo e tema
    def _set_flow_enabled(self, enabled: bool) -> None:
        self.vm.set_flow_enabled(enabled)
        self.flow_panel.sync_controls()
        self.flow_panel.show_flow(self.vm.flow)
        self.ctx.settings.set(SettingsService.FLOW_ENABLED, "1" if enabled else "0")

    def _set_flow_mode(self, mode: FlowMode) -> None:
        self.vm.set_flow_mode(mode)
        self.flow_actions[mode].setChecked(True)
        self.flow_combo.setCurrentIndex(self.flow_combo.findData(mode.value))
        self.flow_panel.sync_controls()
        self.ctx.settings.set(SettingsService.FLOW_MODE, mode.value)

    def _set_dark(self, dark: bool) -> None:
        self.ctx.theme.apply("dark" if dark else "light")
        self.ctx.settings.set(SettingsService.THEME, self.ctx.theme.theme)

    # ================================================================== páginas
    def rename_page(self, index: int) -> None:
        if self.vm.document is None or index < 0:
            return
        current = self.vm.document.pages[index].name
        name, ok = QInputDialog.getText(self, "Renomear página", "Nome da página:", text=current)
        if ok and name.strip():
            self.vm.rename_page(index, name)

    def delete_page(self, index: int) -> None:
        if self.vm.document is None or len(self.vm.document.pages) <= 1:
            return
        name = self.vm.document.pages[index].name
        answer = QMessageBox.question(
            self, "Excluir página",
            f"Excluir a página “{name}” e todo o seu conteúdo?\n\nEsta ação não pode ser desfeita "
            "(o histórico de versões guarda o arquivo salvo).",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.vm.remove_page(index)

    def _page_context_menu(self, pos: object) -> None:
        index = self.page_tabs.tabAt(pos)  # type: ignore[arg-type]
        menu = QMenu(self)
        menu.addAction(self.a_new_page)
        if index >= 0:
            menu.addAction("Renomear…", lambda: self.rename_page(index))
            delete = menu.addAction("Excluir…", lambda: self.delete_page(index))
            delete.setEnabled(self.vm.document is not None and len(self.vm.document.pages) > 1)
        menu.exec(self.page_tabs.mapToGlobal(pos))  # type: ignore[arg-type]

    def _context_menu(self, cell_id: object, global_pos: object) -> None:
        if not self.vm.has_document:
            return
        menu = QMenu(self)
        if cell_id:
            menu.addAction(self.a_edit_label)
            menu.addAction(self.a_duplicate)
            menu.addAction(self.a_delete)
            menu.addSeparator()
            if self.a_add_attr.isEnabled():
                menu.addAction(self.a_add_attr)
                menu.addAction(self.a_add_op)
                menu.addSeparator()
            if self.a_reverse.isEnabled():
                menu.addAction(self.a_reverse)
            if self.a_rotate.isEnabled():
                menu.addAction(self.a_rotate)
            menu.addAction(self.a_front)
            menu.addAction(self.a_back)
            menu.addSeparator()
            menu.addAction("Ver fluxo no painel", lambda: self.side_tabs.setCurrentWidget(self.flow_panel))
        else:
            menu.addAction(self.a_select_all)
            menu.addAction(self.a_fit)
            menu.addSeparator()
            menu.addAction(self.a_new_page)
        menu.exec(global_pos)  # type: ignore[arg-type]

    # ================================================================== janela
    def _restore_window(self) -> None:
        geometry = self.ctx.settings.get(SettingsService.WINDOW_GEOMETRY)
        state = self.ctx.settings.get(SettingsService.WINDOW_STATE)
        try:
            if geometry:
                self.restoreGeometry(QByteArray(base64.b64decode(geometry)))
            if state:
                self.restoreState(QByteArray(base64.b64decode(state)))
        except (ValueError, TypeError):
            log.warning("Não foi possível restaurar a posição da janela.")

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._maybe_save_all():
            event.ignore()
            return
        self._show_panels()  # para guardar o estado certo dos painéis
        try:
            self.ctx.settings.set(SettingsService.WINDOW_GEOMETRY,
                                  base64.b64encode(bytes(self.saveGeometry().data())).decode("ascii"))
            self.ctx.settings.set(SettingsService.WINDOW_STATE,
                                  base64.b64encode(bytes(self.saveState().data())).decode("ascii"))
        except Exception:  # noqa: BLE001 - fechar nunca deve falhar
            log.warning("Não foi possível guardar a posição da janela.", exc_info=True)
        event.accept()

    def about(self) -> None:
        QMessageBox.about(
            self,
            f"Sobre o {APP_DISPLAY_NAME}",
            f"<h3>{APP_DISPLAY_NAME} {APP_VERSION}</h3>"
            f"<p>{APP_FULL_NAME}</p>"
            "<p>Abre e edita diagramas do draw.io e cria diagramas UML 2.2, de dados, de processos, de "
            "circuitos e plantas baixas, destacando o fluxo de objetos conectados ao elemento selecionado.</p>"
            f"<p><b>Banco de dados:</b> {self.ctx.config.describe_database()}</p>",
        )
