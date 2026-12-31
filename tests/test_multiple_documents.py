"""Importação de XML e vários documentos abertos ao mesmo tempo."""

from __future__ import annotations

from pathlib import Path

import pytest

from konektron.domain.model import DiagramDocument
from konektron.infrastructure.drawio_codec import DrawioCodec
from test_ui_smoke import window  # noqa: F401 - fixture da janela


@pytest.fixture
def files(tmp_path: Path) -> list[Path]:
    paths = [tmp_path / "a.xml", tmp_path / "b.xml", tmp_path / "c.drawio"]
    for path in paths:
        DrawioCodec().write(DiagramDocument.blank(path.stem), path)
    return paths


def _names(win) -> list[str]:  # type: ignore[no-untyped-def]
    return [win.document_tabs.tabText(i) for i in range(win.document_tabs.count())]


def _open(win, qtbot, paths: list[Path], total: int) -> None:  # type: ignore[no-untyped-def]
    win.open_paths(paths)
    qtbot.waitUntil(lambda: len(win.vm.sessions) == total)


def test_import_dialog_opens_each_file_in_a_tab(window, qtbot, files, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    from PySide6.QtWidgets import QFileDialog

    monkeypatch.setattr(QFileDialog, "getOpenFileNames", staticmethod(lambda *a, **k: ([str(f) for f in files], "")))
    window.a_import.trigger()
    qtbot.waitUntil(lambda: len(window.vm.sessions) == 3)
    assert _names(window) == ["a.xml", "b.xml", "c.drawio"]
    assert window.vm.path == files[0]
    assert window.page_tabs.tabText(0) == "a"
    window.document_tabs.setCurrentIndex(1)
    assert window.vm.path == files[1]
    assert window.page_tabs.tabText(0) == "b"


def test_bad_file_does_not_block_the_others(window, qtbot, files, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    from PySide6.QtWidgets import QMessageBox

    warnings: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda _p, _t, text, *a: warnings.append(text)))
    other = tmp_path / "outro.xml"
    other.write_text("<nota/>", encoding="utf-8")
    window.open_paths([other, tmp_path / "sumiu.xml", files[0]])
    qtbot.waitUntil(lambda: bool(warnings))
    assert _names(window) == ["a.xml"]
    assert "outro.xml: Este XML não é um diagrama" in warnings[0]
    assert "sumiu.xml: arquivo não encontrado" in warnings[0]


def test_open_file_is_not_duplicated(window, qtbot, files) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _open(window, qtbot, files[:2], 2)
    window.open_paths([files[1]])
    assert len(window.vm.sessions) == 2 and window.vm.path == files[1]


def test_edits_undo_and_save_stay_in_their_document(window, qtbot, files) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _open(window, qtbot, files[:2], 2)
    first, second = window.vm.sessions
    window.vm.add_entry("class.class", 200, 200)
    selected = list(window.vm.selection)
    assert _names(window) == ["● a.xml", "b.xml"]
    window.vm.activate(second)
    assert not window.a_undo.isEnabled() and not window.scene.vertex_items
    window.vm.add_entry("uc.actor", 100, 100)
    window.vm.activate(first)
    assert window.vm.selection == selected and len(window.scene.vertex_items) == 4
    # Salva em segundo plano e troca de aba antes de terminar.
    window.save()
    window.vm.activate(second)
    qtbot.waitUntil(lambda: not first.is_dirty)
    assert second.is_dirty and second.path == files[1]
    window.a_undo.trigger()
    assert not second.is_dirty
    assert len(first.document.pages[0].vertices()) == 4
    assert len(DrawioCodec().read(files[0]).pages[0].vertices()) == 4
    assert not DrawioCodec().read(files[1]).pages[0].vertices()


def test_close_tabs(window, qtbot, files) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _open(window, qtbot, files, 3)
    window.document_tabs.tabCloseRequested.emit(2)
    assert _names(window) == ["a.xml", "b.xml"] and window.vm.path == files[0]
    window.close_document()
    assert _names(window) == ["b.xml"] and window.vm.path == files[1]
    window.close_document()
    assert not window.vm.has_document and window.stack.currentWidget() is window.welcome_scroll


def test_quit_asks_about_every_modified_document(window, qtbot, files, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    _open(window, qtbot, files, 3)
    for session in (window.vm.sessions[0], window.vm.sessions[2]):
        window.vm.activate(session)
        window.vm.add_entry("uc.actor", 100, 100)
    asked: list[str] = []

    def answer(win) -> bool:  # type: ignore[no-untyped-def]
        asked.append(win.vm.display_name)
        return len(asked) < 2  # cancela na segunda pergunta

    monkeypatch.setattr(type(window), "maybe_save", answer)
    assert not window.close()
    assert asked == ["a.xml", "c.drawio"] and len(window.vm.sessions) == 3
    monkeypatch.setattr(type(window), "maybe_save", lambda _w: True)


def test_save_as_refuses_file_open_in_another_tab(window, qtbot, files, monkeypatch) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    from PySide6.QtWidgets import QFileDialog

    _open(window, qtbot, files[:2], 2)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(files[1]), "")))
    assert window.save_as(synchronous=True) is False
    assert window.vm.path == files[0]


def test_drop_files_on_canvas(window, qtbot, files) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
    from PySide6.QtGui import QDragEnterEvent, QDropEvent
    from PySide6.QtWidgets import QApplication

    window.open_sample()
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(f)) for f in files[:2]])
    enter = QDragEnterEvent(QPoint(20, 20), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton,
                            Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(window.view.viewport(), enter)  # o Qt só entrega o "soltar" depois do "entrar"
    assert enter.isAccepted()
    event = QDropEvent(QPointF(20, 20), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton,
                       Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(window.view.viewport(), event)
    qtbot.waitUntil(lambda: len(window.vm.sessions) == 3)


def test_read_utf16_xml(tmp_path: Path) -> None:
    path = tmp_path / "u16.xml"
    text = '<?xml version="1.0" encoding="UTF-16"?>\n' + DrawioCodec().dumps(DiagramDocument.blank("Página ç"))
    path.write_text(text, encoding="utf-16")
    assert DrawioCodec().read(path).pages[0].name == "Página ç"
