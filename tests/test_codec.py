from __future__ import annotations

import html
from pathlib import Path

import pytest

from konektron.domain.exceptions import InvalidDiagramError
from konektron.infrastructure.drawio_codec import DrawioCodec

PLAIN = """<mxfile host="app.diagrams.net" agent="x" version="24.0.0">
  <diagram id="p1" name="Classes">
    <mxGraphModel dx="800" dy="600" grid="1" gridSize="10">
      <root>
        <mxCell id="0" />
        <mxCell id="1" parent="0" />
        <mxCell id="a" value="&lt;b&gt;Cliente&lt;/b&gt;" style="rounded=0;html=1;customKey=7;" vertex="1" parent="1" tags="x">
          <mxGeometry x="40" y="60" width="120" height="60" as="geometry" />
        </mxCell>
        <UserObject label="Pedido" link="https://exemplo" id="b">
          <mxCell style="ellipse;" vertex="1" parent="1">
            <mxGeometry x="300" y="60" width="120" height="60" as="geometry" />
          </mxCell>
        </UserObject>
        <mxCell id="e" value="faz" style="endArrow=open;" edge="1" parent="1" source="a" target="b">
          <mxGeometry relative="1" as="geometry">
            <Array as="points"><mxPoint x="200" y="90" /></Array>
            <mxPoint x="1" y="2" as="sourcePoint" />
          </mxGeometry>
        </mxCell>
        <mxCell id="lbl" value="1..*" style="edgeLabel;" vertex="1" connectable="0" parent="e">
          <mxGeometry x="-0.5" relative="1" as="geometry"><mxPoint as="offset" /></mxGeometry>
        </mxCell>
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>"""


@pytest.fixture
def codec() -> DrawioCodec:
    return DrawioCodec()


def test_parse_plain_file(codec: DrawioCodec) -> None:
    document = codec.loads(PLAIN)
    page = document.pages[0]
    assert page.name == "Classes"
    a = page.get("a")
    assert a.label == "<b>Cliente</b>" and a.is_html
    assert a.extra_attrs == {"tags": "x"}
    b = page.get("b")
    assert b.label == "Pedido" and b.wrapper is not None
    assert b.wrapper.attrs["link"] == "https://exemplo"
    e = page.get("e")
    assert e.geometry is not None and len(e.geometry.points) == 1
    assert e.geometry.source_point is not None and e.geometry.source_point.y == 2
    assert page.get("lbl").geometry.x == -0.5  # type: ignore[union-attr]


def test_roundtrip_preserves_everything(codec: DrawioCodec) -> None:
    first = codec.dumps(codec.loads(PLAIN))
    second = codec.dumps(codec.loads(first))
    assert first == second
    assert 'link="https://exemplo"' in first
    assert 'customKey=7' in first and 'tags="x"' in first


def test_compressed_page(codec: DrawioCodec) -> None:
    document = codec.loads(PLAIN)
    payload = codec.compress(codec.page_to_xml(document.pages[0]))
    compressed = f'<mxfile host="x" compressed="true"><diagram id="z" name="Z">{payload}</diagram></mxfile>'
    loaded = codec.loads(compressed)
    assert loaded.pages[0].name == "Z"
    assert loaded.pages[0].get("a").label == "<b>Cliente</b>"


def test_bare_graph_model(codec: DrawioCodec) -> None:
    inner = PLAIN.split("<diagram", 1)[1].split(">", 1)[1].rsplit("</diagram>", 1)[0]
    document = codec.loads(inner)
    assert len(document.pages) == 1 and "a" in document.pages[0]


def test_drawio_svg(codec: DrawioCodec) -> None:
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" content="{html.escape(PLAIN, quote=True)}"><g/></svg>'
    assert "b" in codec.loads(svg).pages[0]


def test_rejects_doctype(codec: DrawioCodec) -> None:
    with pytest.raises(InvalidDiagramError):
        codec.loads('<!DOCTYPE x [<!ENTITY a "b">]><mxfile/>')


def test_rejects_garbage(codec: DrawioCodec) -> None:
    with pytest.raises(InvalidDiagramError):
        codec.loads("isto não é xml")


def test_write_and_read_file(codec: DrawioCodec, tmp_path: Path) -> None:
    path = tmp_path / "x.drawio"
    codec.write(codec.loads(PLAIN), path)
    assert codec.read(path).pages[0].get("e").target_id == "b"


def test_sample_files_load(codec: DrawioCodec) -> None:
    samples = Path(__file__).resolve().parents[1] / "samples"
    files = list(samples.glob("*.drawio"))
    assert files, "nenhum arquivo de exemplo"
    for file in files:
        assert codec.read(file).pages
