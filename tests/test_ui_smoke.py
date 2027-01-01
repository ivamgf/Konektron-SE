"""Teste de fumaça da interface (pytest-qt, sem abrir janela: plataforma offscreen)."""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")
pytest.importorskip("sqlalchemy")

from konektron.application.services import (  # noqa: E402
    BackupService,
    DocumentService,
    HistoryService,
    PackageService,
    SettingsService,
)
from konektron.domain.flow import FlowMode  # noqa: E402
from konektron.domain.uml_catalog import UmlCatalog  # noqa: E402
from konektron.infrastructure.config import load_config  # noqa: E402
from konektron.infrastructure.database import DatabaseFactory, backup_sqlite  # noqa: E402
from konektron.infrastructure.drawio_codec import DrawioCodec  # noqa: E402
from konektron.infrastructure.package_codec import PackageFolder  # noqa: E402
from konektron.infrastructure.sql_repositories import SqlUnitOfWork  # noqa: E402
from konektron.ui.canvas.items import FlowState  # noqa: E402


@pytest.fixture
def window(qtbot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    from PySide6.QtWidgets import QApplication, QMessageBox

    from konektron.ui.main_window import AppContext, MainWindow
    from konektron.ui.theme.manager import ThemeManager

    config = replace(load_config(), db_engine="sqlite", sqlite_path=tmp_path / "ui.db")
    factory = DatabaseFactory(config)
    engine = factory.create_engine()
    sessions = factory.prepare(engine)
    uow = lambda: SqlUnitOfWork(sessions)  # noqa: E731
    codec = DrawioCodec()
    catalog = UmlCatalog()
    history = HistoryService(codec, uow)
    documents = DocumentService(codec, uow, history, catalog)
    theme = ThemeManager(QApplication.instance())
    theme.apply("light")
    ctx = AppContext(config, documents, history, SettingsService(uow),
                     BackupService(lambda dest: backup_sqlite(engine, dest)), catalog, theme,
                     PackageService(catalog, PackageFolder(tmp_path / "packages")))
    # Sem janelas modais nos testes (na plataforma offscreen elas esperariam um clique para sempre).
    monkeypatch.setattr(MainWindow, "maybe_save", lambda self: True)
    for name in ("warning", "critical", "information", "about"):
        monkeypatch.setattr(QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    win = MainWindow(ctx)
    qtbot.addWidget(win)
    win.show()
    yield win
    win.vm.close_document()
    win.close()
    engine.dispose()


def test_open_sample_and_highlight_flow(window) -> None:  # type: ignore[no-untyped-def]
    window.open_sample()
    scene = window.scene
    assert scene.vertex_items and scene.edge_items
    page = window.vm.page
    pedido = next(c for c in page.vertices() if c.label == "Pedido")
    window.vm.set_flow_mode(FlowMode.DIRECTED)
    window.vm.select([pedido.id])
    assert scene.vertex_items[pedido.id].flow_state is FlowState.FOCUS
    categoria = next(c for c in page.vertices() if c.label == "Categoria")
    assert scene.vertex_items[categoria.id].flow_state is FlowState.DIM
    cliente = next(c for c in page.vertices() if c.label == "Cliente")
    assert scene.vertex_items[cliente.id].flow_state is FlowState.LIT
    window.vm.select([])
    assert scene.vertex_items[categoria.id].flow_state is FlowState.NORMAL


def test_add_undo_save_and_reopen(window, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    opened = window.ctx.documents.new_document("class")
    window.vm.load(opened)
    window.vm.add_entry("class.class", 200, 200)
    assert len(window.scene.vertex_items) == 4
    window.vm.undo_stack.undo()
    assert not window.scene.vertex_items
    window.vm.undo_stack.redo()
    assert len(window.scene.vertex_items) == 4
    target = tmp_path / "novo.drawio"
    assert window._save_to(target, synchronous=True)
    assert not window.vm.is_dirty
    reopened = DrawioCodec().read(target)
    assert len(reopened.pages[0].vertices()) == 4


def test_connect_two_elements(window) -> None:  # type: ignore[no-untyped-def]
    window.vm.load(window.ctx.documents.new_document("usecase"))
    window.vm.add_entry("uc.actor", 100, 100)
    actor = window.vm.selection[0]
    window.vm.add_entry("uc.usecase", 400, 100)
    usecase = window.vm.selection[0]
    window.vm.begin_connect("uc.include")
    window.vm.connect(actor, usecase)
    edge_id = window.vm.selection[0]
    assert edge_id in window.scene.edge_items
    assert len(window.scene.edge_items[edge_id].points) >= 2


def test_move_and_resize_commands(window) -> None:  # type: ignore[no-untyped-def]
    window.vm.load(window.ctx.documents.new_document("activity"))
    window.vm.add_entry("act.action", 300, 300)
    cell_id = window.vm.selection[0]
    before = window.vm.cell(cell_id).geometry.x
    window.vm.move({cell_id: (25.0, 10.0)})
    assert window.vm.cell(cell_id).geometry.x == before + 25
    window.vm.resize(cell_id, 0, 0, 200, 90)
    assert window.vm.cell(cell_id).geometry.width == 200


def test_corner_bar_survives_and_theme_changes(window) -> None:  # type: ignore[no-untyped-def]
    window.open_sample()
    assert window.menuBar().cornerWidget() is window.corner_bar
    assert window.search.isVisible()
    window.a_theme.trigger()  # refaz os ícones de todos os botões
    assert window.ctx.theme.theme == "dark"
    window.a_palette.trigger()
    assert window.palette_dock.isHidden()
