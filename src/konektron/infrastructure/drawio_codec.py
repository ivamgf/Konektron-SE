"""Leitura e escrita de arquivos draw.io (.drawio, .xml e .drawio.svg).

Suporta:
* ``<mxfile>`` com várias páginas (``<diagram>``), compactadas ou não;
* ``<mxGraphModel>`` solto (exportação "XML" antiga);
* ``.drawio.svg`` (o diagrama vem no atributo ``content`` do ``<svg>``);
* ``<UserObject>``/``<object>`` com propriedades personalizadas.

Atributos e elementos desconhecidos são preservados para não perder nada ao salvar.
A gravação é sempre em XML não compactado, que o draw.io abre normalmente.
"""

from __future__ import annotations

import base64
import codecs
import re
import urllib.parse
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

from konektron.domain.exceptions import InvalidDiagramError, UnsupportedFileError
from konektron.domain.model import Cell, DiagramDocument, DiagramPage, Geometry, Point, Wrapper
from konektron.domain.style import Style

_CELL_KNOWN = frozenset({"id", "value", "style", "parent", "vertex", "edge", "source", "target"})
_GEO_KNOWN = frozenset({"x", "y", "width", "height", "relative", "as"})
_WRAPPER_TAGS = frozenset({"UserObject", "object"})
SUPPORTED_SUFFIXES = (".drawio", ".xml", ".dio", ".svg")
APP_HOST = "Konektron SE"
PACKAGE_TAG = "konektron-package"  # pacotes de elementos (package_codec.py)


def decode_text(data: bytes) -> str:
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


class DrawioCodec:
    """Converte entre arquivos draw.io e o modelo de domínio."""

    # ------------------------------------------------------------------ arquivos
    def read(self, path: Path) -> DiagramDocument:
        if path.suffix.lower() not in SUPPORTED_SUFFIXES:
            raise UnsupportedFileError(f"Tipo de arquivo não suportado: {path.suffix}")
        return self.loads(decode_text(path.read_bytes()))

    def write(self, document: DiagramDocument, path: Path) -> None:
        data = self.dumps(document)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(data, encoding="utf-8")
        tmp.replace(path)  # gravação atômica: nunca deixa um arquivo pela metade

    # ------------------------------------------------------------------ leitura
    def loads(self, text: str) -> DiagramDocument:
        if "<!DOCTYPE" in text[:2048] or "<!ENTITY" in text:
            raise InvalidDiagramError("Arquivos com DOCTYPE/ENTITY não são aceitos por segurança.")
        try:
            root = ET.fromstring(text.lstrip("﻿"))
        except ET.ParseError as exc:
            raise InvalidDiagramError(f"XML inválido: {exc}") from exc

        tag = _local(root.tag)
        if tag == "svg":
            content = root.get("content")
            if not content:
                raise InvalidDiagramError("Este SVG não contém um diagrama do draw.io.")
            return self.loads(content)
        if tag == "mxGraphModel":
            return DiagramDocument([self._parse_model(root, "page-1", "Página-1", {})])
        if tag == PACKAGE_TAG:
            raise InvalidDiagramError("Este XML é um pacote de elementos. Use Arquivo → Importar pacotes.")
        if tag != "mxfile":
            raise InvalidDiagramError(f"Este XML não é um diagrama do draw.io (elemento raiz <{tag}>).")

        pages: list[DiagramPage] = []
        for index, diagram in enumerate(root.findall("diagram"), start=1):
            page_id = diagram.get("id") or f"page-{index}"
            name = diagram.get("name") or f"Página-{index}"
            diagram_attrs = {k: v for k, v in diagram.attrib.items() if k not in ("id", "name")}
            model_el = diagram.find("mxGraphModel")
            if model_el is None:
                payload = (diagram.text or "").strip()
                if not payload:
                    pages.append(DiagramPage.blank(name))
                    continue
                model_el = ET.fromstring(self.decompress(payload))
            pages.append(self._parse_model(model_el, page_id, name, diagram_attrs))
        if not pages:
            raise InvalidDiagramError("O arquivo não tem nenhuma página de diagrama.")
        file_attrs = {k: v for k, v in root.attrib.items() if k != "compressed"}
        return DiagramDocument(pages, file_attrs)

    def _parse_model(
        self, model_el: ET.Element, page_id: str, name: str, diagram_attrs: dict[str, str]
    ) -> DiagramPage:
        root_el = model_el.find("root")
        if root_el is None:
            raise InvalidDiagramError(f"A página '{name}' não tem o elemento <root>.")
        cells: list[Cell] = []
        for element in root_el:
            tag = _local(element.tag)
            if tag == "mxCell":
                cells.append(self._parse_cell(element, None))
            elif tag in _WRAPPER_TAGS:
                inner = element.find("mxCell")
                if inner is None:
                    inner = ET.Element("mxCell")
                wrapper_attrs = {k: v for k, v in element.attrib.items() if k != "id"}
                cell = self._parse_cell(inner, Wrapper(tag, wrapper_attrs))
                cell.id = element.get("id") or cell.id
                cells.append(cell)
        page = DiagramPage(page_id, name, cells, dict(model_el.attrib), diagram_attrs)
        if page.root_id() is None:
            raise InvalidDiagramError(f"A página '{name}' não tem célula raiz.")
        return page

    def _parse_cell(self, element: ET.Element, wrapper: Wrapper | None) -> Cell:
        attrs = element.attrib
        cell = Cell(
            id=attrs.get("id", ""),
            parent_id=attrs.get("parent"),
            value=attrs.get("value", ""),
            style=Style.parse(attrs.get("style")),
            vertex=attrs.get("vertex") == "1",
            edge=attrs.get("edge") == "1",
            source_id=attrs.get("source"),
            target_id=attrs.get("target"),
            extra_attrs={k: v for k, v in attrs.items() if k not in _CELL_KNOWN},
            wrapper=wrapper,
        )
        for child in element:
            if _local(child.tag) == "mxGeometry":
                cell.geometry = self._parse_geometry(child)
            else:
                cell.extra_children.append(ET.tostring(child, encoding="unicode"))
        return cell

    @staticmethod
    def _parse_geometry(element: ET.Element) -> Geometry:
        a = element.attrib
        geo = Geometry(
            x=_num(a.get("x")),
            y=_num(a.get("y")),
            width=_num(a.get("width")),
            height=_num(a.get("height")),
            relative=a.get("relative") == "1",
            extra_attrs={k: v for k, v in a.items() if k not in _GEO_KNOWN},
        )
        for child in element:
            tag = _local(child.tag)
            role = child.get("as")
            if tag == "mxPoint" and role in ("sourcePoint", "targetPoint", "offset"):
                point = Point(_num(child.get("x")), _num(child.get("y")))
                if role == "sourcePoint":
                    geo.source_point = point
                elif role == "targetPoint":
                    geo.target_point = point
                else:
                    geo.offset = point
            elif tag == "Array" and role == "points":
                geo.points = [
                    Point(_num(p.get("x")), _num(p.get("y"))) for p in child if _local(p.tag) == "mxPoint"
                ]
            else:
                geo.extra_children.append(ET.tostring(child, encoding="unicode"))
        return geo

    # ------------------------------------------------------------------ escrita
    def dumps(self, document: DiagramDocument) -> str:
        attrs = dict(document.file_attrs)
        attrs["host"] = APP_HOST
        attrs.setdefault("agent", "Konektron SE")
        root = ET.Element("mxfile", attrs)
        for page in document.pages:
            diagram = ET.SubElement(root, "diagram", {"id": page.id, "name": page.name, **page.diagram_attrs})
            diagram.append(self._model_element(page))
        ET.indent(root, space="  ")
        return ET.tostring(root, encoding="unicode") + "\n"

    def page_to_xml(self, page: DiagramPage) -> str:
        return ET.tostring(self._model_element(page), encoding="unicode")

    def _model_element(self, page: DiagramPage) -> ET.Element:
        model = ET.Element("mxGraphModel", page.model_attrs)
        root = ET.SubElement(model, "root")
        for cell in page:
            root.append(self._cell_element(cell))
        return model

    def _cell_element(self, cell: Cell) -> ET.Element:
        attrs: dict[str, str] = {}
        if cell.wrapper is None:
            attrs["id"] = cell.id
            if cell.value or cell.vertex or cell.edge:
                attrs["value"] = cell.value
        style = cell.style.to_string()
        if style:
            attrs["style"] = style
        if cell.parent_id is not None:
            attrs["parent"] = cell.parent_id
        if cell.vertex:
            attrs["vertex"] = "1"
        if cell.edge:
            attrs["edge"] = "1"
        if cell.source_id:
            attrs["source"] = cell.source_id
        if cell.target_id:
            attrs["target"] = cell.target_id
        attrs.update(cell.extra_attrs)
        element = ET.Element("mxCell", attrs)
        if cell.geometry is not None:
            element.append(self._geometry_element(cell.geometry))
        for raw in cell.extra_children:
            element.append(ET.fromstring(raw))
        if cell.wrapper is None:
            return element
        wrapper = ET.Element(cell.wrapper.tag, {**cell.wrapper.attrs, "id": cell.id})
        wrapper.append(element)
        return wrapper

    @staticmethod
    def _geometry_element(geo: Geometry) -> ET.Element:
        attrs: dict[str, str] = {}
        for key, value in (("x", geo.x), ("y", geo.y), ("width", geo.width), ("height", geo.height)):
            if value:
                attrs[key] = _fmt(value)
        if geo.relative:
            attrs["relative"] = "1"
        attrs.update(geo.extra_attrs)
        attrs["as"] = "geometry"
        element = ET.Element("mxGeometry", attrs)
        for role, point in (("sourcePoint", geo.source_point), ("targetPoint", geo.target_point)):
            if point is not None:
                element.append(_point_element(point, role))
        if geo.points:
            array = ET.SubElement(element, "Array", {"as": "points"})
            for point in geo.points:
                array.append(_point_element(point, None))
        if geo.offset is not None:
            element.append(_point_element(geo.offset, "offset"))
        for raw in geo.extra_children:
            element.append(ET.fromstring(raw))
        return element

    # ------------------------------------------------------------------ compactação
    @staticmethod
    def decompress(payload: str) -> str:
        """Formato do draw.io: base64 → deflate "raw" → encodeURIComponent."""
        try:
            data = base64.b64decode(payload)
            inflated = zlib.decompress(data, -15).decode("utf-8")
            return urllib.parse.unquote(inflated)
        except (ValueError, zlib.error, UnicodeDecodeError) as exc:
            raise InvalidDiagramError("Não foi possível descompactar a página do diagrama.") from exc

    @staticmethod
    def compress(xml: str) -> str:
        encoded = urllib.parse.quote(xml, safe="~()*!.'-_")
        compressor = zlib.compressobj(9, zlib.DEFLATED, -15)
        data = compressor.compress(encoded.encode("utf-8")) + compressor.flush()
        return base64.b64encode(data).decode("ascii")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _num(value: str | None) -> float:
    if not value:
        return 0.0
    try:
        return float(value)
    except ValueError:
        match = re.match(r"-?\d+(\.\d+)?", value)
        return float(match.group()) if match else 0.0


def _fmt(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{round(value, 4):f}".rstrip("0").rstrip(".")


def _point_element(point: Point, role: str | None) -> ET.Element:
    attrs: dict[str, str] = {}
    if point.x:
        attrs["x"] = _fmt(point.x)
    if point.y:
        attrs["y"] = _fmt(point.y)
    if role:
        attrs["as"] = role
    return ET.Element("mxPoint", attrs)
