from __future__ import annotations

import pytest

from konektron.domain.exceptions import InvalidDiagramError
from konektron.domain.flow import FlowAnalyzer, FlowMode
from konektron.domain.layout import apply_stack_layout
from konektron.domain.model import DiagramDocument, DiagramPage
from konektron.domain.style import Style
from konektron.domain.uml_catalog import ENTRIES, UML_GROUPS, UmlCatalog


# --------------------------------------------------------------------------- Style
def test_style_parse_and_roundtrip() -> None:
    style = Style.parse("ellipse;whiteSpace=wrap;html=1;fillColor=#fff;")
    assert style.names == ("ellipse",)
    assert style.get("fillColor") == "#fff"
    assert style.shape == "ellipse"
    assert style.to_string() == "ellipse;whiteSpace=wrap;html=1;fillColor=#fff;"


def test_style_with_value_replaces_in_place_and_removes() -> None:
    style = Style.parse("a=1;b=2;")
    assert style.with_value("a", "9").to_string() == "a=9;b=2;"
    assert style.with_value("c", "3").to_string() == "a=1;b=2;c=3;"
    assert style.with_value("a", None).to_string() == "b=2;"


def test_explicit_shape_wins_over_style_name() -> None:
    assert Style.parse("ellipse;shape=endState;").shape == "endState"
    assert Style.parse("rounded=1;").shape == "rectangle"


# --------------------------------------------------------------------------- Model
def test_remove_cascades_to_children_and_edges(chain_page: DiagramPage) -> None:
    removed = {c.id for c in chain_page.remove(["K"])}
    assert removed == {"K", "k1", "k1c"}
    assert "C" in chain_page


def test_absolute_rect_uses_parent_offset(chain_page: DiagramPage) -> None:
    rect = chain_page.absolute_rect(chain_page.get("k1"))
    assert (rect.x, rect.y) == (0, 226)


def test_snapshot_restore(chain_page: DiagramPage) -> None:
    state = chain_page.snapshot()
    chain_page.remove(["A"])
    chain_page.restore(state)
    assert "A" in chain_page and "ab" in chain_page


def test_document_needs_a_page() -> None:
    document = DiagramDocument.blank()
    with pytest.raises(InvalidDiagramError):
        document.remove_page(0)


# --------------------------------------------------------------------------- Flow
def test_directed_flow_follows_arrows(chain_page: DiagramPage) -> None:
    result = FlowAnalyzer(chain_page).analyze("B", FlowMode.DIRECTED)
    assert result.unit_ids == {"A", "B", "C", "D"}
    assert result.edge_ids == {"ab", "bc", "db"}
    assert "E" not in result.vertex_ids


def test_downstream_only(chain_page: DiagramPage) -> None:
    result = FlowAnalyzer(chain_page).analyze("A", FlowMode.DOWNSTREAM)
    assert result.unit_ids == {"A", "B", "C"}
    assert "db" not in result.edge_ids


def test_upstream_only(chain_page: DiagramPage) -> None:
    result = FlowAnalyzer(chain_page).analyze("C", FlowMode.UPSTREAM)
    assert result.unit_ids == {"C", "B", "A", "D", "K"}


def test_neighbors_only_direct(chain_page: DiagramPage) -> None:
    result = FlowAnalyzer(chain_page).analyze("A", FlowMode.NEIGHBORS)
    assert result.unit_ids == {"A", "B"}
    assert result.edge_ids == {"ab"}


def test_member_belongs_to_its_class(chain_page: DiagramPage) -> None:
    analyzer = FlowAnalyzer(chain_page)
    assert analyzer.unit_of("k1") == "K"
    result = analyzer.analyze("K", FlowMode.NEIGHBORS)
    assert {"K", "k1", "C"} <= result.vertex_ids
    assert "k1c" in result.edge_ids


def test_component_mode_ignores_direction(chain_page: DiagramPage) -> None:
    result = FlowAnalyzer(chain_page).analyze("D", FlowMode.COMPONENT)
    assert result.unit_ids == {"A", "B", "C", "D", "K"}


def test_edge_selection_highlights_its_ends(chain_page: DiagramPage) -> None:
    result = FlowAnalyzer(chain_page).analyze("bc")
    assert result.unit_ids == {"B", "C"}
    assert result.edge_ids == {"bc"}


def test_incoming_outgoing(chain_page: DiagramPage) -> None:
    result = FlowAnalyzer(chain_page).analyze("B", FlowMode.NEIGHBORS)
    assert {link.edge_id for link in result.incoming()} == {"ab", "db"}
    assert {link.edge_id for link in result.outgoing()} == {"bc"}


# --------------------------------------------------------------------------- Catalog
def test_catalog_keys_unique_and_styles_parse() -> None:
    keys = [e.key for e in ENTRIES]
    assert len(keys) == len(set(keys))
    for entry in ENTRIES:
        assert Style.parse(entry.style).to_string()


def test_every_diagram_type_has_known_categories() -> None:
    catalog = UmlCatalog()
    known = {c.key for c in catalog.categories()}
    uml = [t for t in catalog.diagram_types() if t.group in UML_GROUPS]
    assert len(uml) == 14  # os 14 diagramas da UML 2.2
    assert {t.key for t in catalog.diagram_types()} >= {"mer", "der", "bpmn", "dfd", "ontology"}
    for diagram_type in catalog.diagram_types():
        assert set(diagram_type.categories) <= known
    for category in known:
        assert catalog.entries(category), category


def test_instantiate_class_applies_stack_layout() -> None:
    page = DiagramPage.blank("p")
    catalog = UmlCatalog()
    cells = catalog.instantiate("class.class", page, 10, 20)
    klass = cells[0]
    assert klass.geometry is not None
    assert len(cells) == 4  # classe + atributo + separador + método
    assert klass.geometry.height == 26 + 26 + 8 + 26
    member = catalog.add_member(page, klass.id, "+ novo: int", operation=False)
    rows = page.children_of(klass.id)
    assert rows[1] is member  # entra antes do separador
    assert klass.geometry.height == 26 + 26 * 3 + 8


def test_create_edge_between_vertices() -> None:
    page = DiagramPage.blank("p")
    catalog = UmlCatalog()
    a = catalog.instantiate("uc.actor", page, 0, 0)[0]
    b = catalog.instantiate("uc.usecase", page, 200, 0)[0]
    edge = catalog.create_edge("uc.include", page, a.id, b.id)
    assert edge.edge and edge.value == "«include»"
    assert FlowAnalyzer(page).analyze(a.id).unit_ids == {a.id, b.id}


def test_stack_layout_respects_resize_parent() -> None:
    page = DiagramPage.blank("p")
    UmlCatalog().instantiate("class.interface", page, 0, 0)
    klass = page.vertices()[0]
    assert klass.geometry is not None
    klass.geometry.width = 300
    apply_stack_layout(page, klass.id)
    assert all(c.geometry and c.geometry.width == 300 for c in page.children_of(klass.id))


@pytest.mark.parametrize("key", ["mer.entity", "mer.multivalued", "der.table", "bpmn.user_task",
                                 "bpmn.gw_exclusive", "dfd.process", "dfd.store_gs", "ont.class"])
def test_new_notations_instantiate(key: str) -> None:
    page = DiagramPage.blank("p")
    cells = UmlCatalog().instantiate(key, page, 0, 0)
    assert cells and cells[0].vertex


def test_der_table_rows_belong_to_table_in_flow() -> None:
    page = DiagramPage.blank("p")
    catalog = UmlCatalog()
    cliente = catalog.instantiate("der.table", page, 0, 0)[0]
    pedido = catalog.instantiate("der.table", page, 300, 0)[0]
    fk_row = page.children_of(pedido.id)[-1]
    edge = catalog.create_edge("der.one_many", page, cliente.id, fk_row.id)
    result = FlowAnalyzer(page).analyze(cliente.id, FlowMode.DOWNSTREAM)
    assert pedido.id in result.unit_ids and edge.id in result.edge_ids
