"""Pacotes em XML, planta baixa e estado inicial da paleta."""

from __future__ import annotations

from pathlib import Path

import pytest

from konektron.application.services import PackageService
from konektron.domain.exceptions import InvalidDiagramError, InvalidPackageError
from konektron.domain.floorplan_catalog import FLOORPLAN_CATEGORIES, FLOORPLAN_ENTRIES
from konektron.domain.model import DiagramDocument, DiagramPage
from konektron.domain.stencil import is_stencil
from konektron.domain.style import Style
from konektron.domain.uml_catalog import UmlCatalog
from konektron.infrastructure.drawio_codec import DrawioCodec
from konektron.infrastructure.package_codec import PackageFolder, loads
from test_ui_smoke import window  # noqa: F401 - fixture da janela

SAMPLE = Path(__file__).resolve().parents[1] / "samples" / "pacote_jardim.xml"
VERTEX = '<vertex id="v" title="V"/>'


def _xml(body: str = VERTEX, attrs: str = 'id="p" title="P"') -> str:
    return f'<konektron-package {attrs}><category id="c" title="C">{body}</category></konektron-package>'


# =============================================================================== formato
def test_sample_package_is_read_and_usable() -> None:
    package = PackageFolder(SAMPLE.parent).read(SAMPLE)
    catalog = UmlCatalog()
    catalog.install(package)
    assert catalog.diagram_type(package.diagram.key).title == "Jardim e Paisagismo"
    assert {c.key for c in catalog.categories()} >= set(package.diagram.categories)
    assert [e.title for e in catalog.search("coqueiro")] == ["Palmeira"]
    page = DiagramPage.blank("p")
    palm = catalog.instantiate("jardim:palmeira", page, 0, 0)[0]
    assert is_stencil(palm.style.shape) and catalog.shape_name(palm.style) == "Palmeira"
    pool = catalog.instantiate("jardim:piscina", page, 0, 0)
    assert len(pool) == 2 and pool[1].parent_id == pool[0].id
    catalog.create_edge("jardim:caminho", page, palm.id, pool[0].id)
    codec = DrawioCodec()
    loaded = codec.loads(codec.dumps(DiagramDocument([page]))).pages[0]
    assert loaded.get(palm.id).style == palm.style


@pytest.mark.parametrize(("text", "message"), [
    ("<a", "XML inválido"),
    ("<nota/>", "não é um pacote"),
    ("<mxfile/>", "Importar XML"),
    ('<!DOCTYPE x [<!ENTITY a "b">]>' + _xml(), "DOCTYPE"),
    (_xml(attrs='id="p" title="P" version="2"'), "Versão"),
    (_xml(attrs='id="p"'), "title"),
    (_xml(attrs='id="../fora" title="P"'), "id inválido"),
    (_xml(""), "não tem elementos"),
    ('<konektron-package id="p" title="P"/>', "nenhuma categoria"),
    (_xml(VERTEX * 2), "repetido: v"),
    (_xml("<vertice/>"), "não esperado"),
    (_xml('<vertex id="v" title="V" width="nan"/>'), "width"),
    (_xml('<vertex id="v" title="V" height="0"/>'), "maior que zero"),
    (_xml('<vertex id="v" title="V"><child value="sem tamanho"/></vertex>'), "width"),
    (_xml('<vertex id="v" title="V"><shape w="1" h="1"/></vertex>'), "foreground"),
])
def test_invalid_packages_are_rejected(text: str, message: str) -> None:
    with pytest.raises(InvalidPackageError, match=message):
        loads(text)


def test_package_opened_as_diagram_points_to_the_right_menu() -> None:
    with pytest.raises(InvalidDiagramError, match="Importar pacotes"):
        DrawioCodec().read(SAMPLE)


# =============================================================================== instalação
def test_installed_packages_are_loaded_next_time(tmp_path: Path) -> None:
    folder = PackageFolder(tmp_path / "packages")
    service = PackageService(UmlCatalog(), folder)
    assert service.load_installed() == []  # a pasta ainda não existe
    service.install(service.read(SAMPLE), SAMPLE)
    broken = tmp_path / "packages" / "pacote-ruim.xml"
    broken.write_text("<a", encoding="utf-8")
    catalog = UmlCatalog()
    assert PackageService(catalog, folder).load_installed() == [broken]
    assert catalog.get("jardim:palmeira")


def test_reinstalling_replaces_the_package() -> None:
    catalog = UmlCatalog()
    total = len(catalog.entries())
    catalog.install(loads(_xml(VERTEX + '<vertex id="w" title="W"/>')))
    catalog.install(loads(_xml('<vertex id="v" title="Novo"/>')))
    assert len(catalog.entries()) == total + 1
    assert catalog.get("p:v").title == "Novo"
    assert sum(d.key == "p:" for d in catalog.diagram_types()) == 1


# =============================================================================== planta baixa
def test_floorplan_package() -> None:
    catalog = UmlCatalog()
    diagram = catalog.diagram_type("floorplan")
    assert {c.key for c in FLOORPLAN_CATEGORIES} < set(diagram.categories)
    door = catalog.get("pb.door80")
    assert (door.width, door.height) == (80, 95)  # folha de 80 cm + parede de 15 cm


@pytest.mark.parametrize("entry", FLOORPLAN_ENTRIES, ids=lambda e: e.key)
def test_floorplan_symbol_is_drawn(qtbot, entry) -> None:  # type: ignore[no-untyped-def]
    from konektron.ui.canvas.icon_render import render_entry_icon
    from konektron.ui.canvas.stencils import load_stencil
    from konektron.ui.theme.tokens import LIGHT

    style = Style.parse(entry.style)
    if is_stencil(style.shape):
        stencil = load_stencil(style.shape)
        assert stencil is not None and (stencil.width, stencil.height) == (entry.width, entry.height)
    image = render_entry_icon(entry, UmlCatalog(), 64, LIGHT).toImage()
    assert any(image.pixelColor(x, y).alpha() for x in range(64) for y in range(64))


# =============================================================================== interface
def _open_sections(win) -> set[str]:  # type: ignore[no-untyped-def]
    sections = win.palette.sections
    assert all(s.expanded != s.body.isHidden() for s in sections.values())
    return {key for key, section in sections.items() if section.expanded}


def _choose(monkeypatch, *paths: Path) -> None:  # type: ignore[no-untyped-def]
    from PySide6.QtWidgets import QFileDialog

    monkeypatch.setattr(QFileDialog, "getOpenFileNames", staticmethod(lambda *a, **k: ([str(p) for p in paths], "")))


def test_sections_start_closed_and_stay_closed_when_opening_files(window, qtbot) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    assert _open_sections(window) == set()
    assert window.palette._empty.isHidden()
    window.open_sample()
    assert _open_sections(window) == set()
    window.open_paths([SAMPLE.parent / "exemplo_konektron.drawio"])
    qtbot.waitUntil(lambda: len(window.vm.sessions) == 2)
    assert _open_sections(window) == set()
    window.palette.sections["classes"].header.click()
    assert _open_sections(window) == {"classes"}


def test_search_opens_matches_and_closes_them_at_the_end(window) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    palette = window.palette
    palette.sections["bpmn"].header.click()
    palette.search.setText("sanitário")
    assert palette.sections["pb_cozinha_banho"].expanded
    palette.search.setText("sofá")
    assert palette.sections["pb_moveis"].expanded
    palette.search.clear()
    assert _open_sections(window) == {"bpmn"}


def test_import_from_menu_updates_the_palette(window, monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    from PySide6.QtWidgets import QMessageBox

    menu = window.menuBar().actions()[0].menu()
    assert window.a_import_packages in menu.actions()
    warnings: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda _p, _t, text, *a: warnings.append(text)))
    other = tmp_path / "outro.xml"
    other.write_text("<nota/>", encoding="utf-8")
    window.vm.load(window.ctx.documents.new_document())
    window.palette.sections["bpmn"].header.click()
    _choose(monkeypatch, other, SAMPLE)
    window.a_import_packages.trigger()
    assert len(warnings) == 1 and "outro.xml: Este XML não é um pacote" in warnings[0]
    assert window.palette.package.currentText() == "Jardim e Paisagismo"
    assert window.palette._empty.isHidden()
    assert {"jardim:plantas", "jardim:lazer"} <= _open_sections(window)
    assert window.inspector.edge_type.findData("jardim:caminho") > 0
    assert (tmp_path / "packages" / "pacote-jardim.xml").exists()
    window._on_palette_entry("jardim:palmeira")
    assert window.vm.cell(window.vm.selection[0]).geometry.width == 100


def test_replacing_a_package_asks_first(window, monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    from PySide6.QtWidgets import QMessageBox

    path = tmp_path / "p.xml"
    path.write_text(_xml(), encoding="utf-8")
    _choose(monkeypatch, path)
    window.import_packages()
    assert _open_sections(window) == set()  # na tela inicial nada é aberto
    count = len(window.palette.sections)
    path.write_text(_xml('<vertex id="v" title="Novo"/>'), encoding="utf-8")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.No))
    window.import_packages()
    assert window.ctx.catalog.get("p:v").title == "V"
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    window.import_packages()
    assert window.ctx.catalog.get("p:v").title == "Novo"
    assert len(window.palette.sections) == count
