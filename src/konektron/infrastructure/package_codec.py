"""Pacotes de elementos em XML (``<konektron-package>``): leitura, validação e pasta dos importados.

O formato está descrito no README e em ``samples/pacote_jardim.xml``.
"""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from konektron.domain.catalog import (
    ChildSpec,
    DiagramType,
    PaletteCategory,
    PaletteEntry,
    PalettePackage,
)
from konektron.domain.exceptions import InvalidDiagramError, InvalidPackageError
from konektron.domain.stencil import decode, encode
from konektron.domain.style import Style
from konektron.infrastructure.drawio_codec import PACKAGE_TAG, decode_text

MAX_FILE_BYTES = 5_000_000
MAX_SIZE = 10_000.0
DEFAULT_GROUP = "Pacotes – Importados"
FORMAT_VERSION = "1"
_ID = re.compile(r"[a-z0-9][a-z0-9_.-]{0,63}")


def loads(text: str) -> PalettePackage:
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise InvalidPackageError("Arquivos com DOCTYPE/ENTITY não são aceitos por segurança.")
    try:
        root = ET.fromstring(text.lstrip("\ufeff"))
    except ET.ParseError as exc:
        raise InvalidPackageError(f"XML inválido: {exc}") from exc
    if root.tag in ("mxfile", "mxGraphModel"):
        raise InvalidPackageError("Este XML é um diagrama, não um pacote. Use Arquivo → Importar XML.")
    if root.tag != PACKAGE_TAG:
        raise InvalidPackageError(f"Este XML não é um pacote de elementos (elemento raiz <{root.tag}>, "
                                  f"esperado <{PACKAGE_TAG}>).")
    if root.get("version", FORMAT_VERSION) != FORMAT_VERSION:
        raise InvalidPackageError(f"Versão de pacote não suportada: {root.get('version')}.")

    package_id = _id(root)
    categories: list[PaletteCategory] = []
    entries: list[PaletteEntry] = []
    for node in _children(root, "category"):
        # O prefixo evita conflito com os pacotes do app e com outros importados (":" não é aceito nos ids).
        category = PaletteCategory(f"{package_id}:{_id(node)}", _required(node, "title"))
        elements = [_entry(item, package_id, category.key) for item in _children(node, "vertex", "edge")]
        if not elements:
            raise InvalidPackageError(f"A categoria “{category.title}” não tem elementos.")
        categories.append(category)
        entries.extend(elements)
    if not categories:
        raise InvalidPackageError("O pacote não tem nenhuma categoria (<category>).")
    _unique([c.key for c in categories], "categoria")
    _unique([e.key for e in entries], "elemento")

    diagram = DiagramType(f"{package_id}:", _required(root, "title"), root.get("group", "").strip() or DEFAULT_GROUP,
                          (*(c.key for c in categories), "anotacoes"), root.get("description", ""))
    return PalettePackage(package_id, diagram, tuple(categories), tuple(entries))


# =============================================================================== elementos
def _entry(node: ET.Element, package_id: str, category: str) -> PaletteEntry:
    key, title = f"{package_id}:{_id(node)}", _required(node, "title")
    value, keywords = node.get("value", ""), node.get("keywords", "")
    if node.tag == "edge":
        _children(node)
        return PaletteEntry(key, title, category, "edge", node.get("style", ""), value, keywords=keywords)
    children = tuple(
        ChildSpec(_style(child), child.get("value", ""), _number(child, "x", 0.0), _number(child, "y", 0.0),
                  _size(child, "width"), _size(child, "height"))
        for child in _children(node, "child", "shape") if child.tag == "child")
    return PaletteEntry(key, title, category, "vertex", _style(node), value, _size(node, "width", 120.0),
                        _size(node, "height", 60.0), children, keywords, node.get("badge", ""))


def _style(node: ET.Element) -> str:
    """Estilo do draw.io; um ``<shape>`` (stencil) dentro do elemento vira o valor de ``shape``."""
    style = node.get("style", "")
    shapes = [c for c in node if c.tag == "shape"]
    if node.tag == "child":
        _children(node, "shape")
    if not shapes:
        return style
    shape = shapes[0]
    if len(shapes) > 1 or (shape.find("foreground") is None and shape.find("background") is None):
        raise InvalidPackageError(f"{_name(node)}: use um só <shape>, com <foreground> ou <background>.")
    _size(shape, "w", 100.0)
    _size(shape, "h", 100.0)
    shape.tail = None
    encoded = encode(ET.tostring(shape, encoding="unicode"))
    try:
        decode(encoded)  # o mesmo limite de tamanho usado ao desenhar
    except InvalidDiagramError as exc:
        raise InvalidPackageError(f"{_name(node)}: {exc}") from exc
    return Style.parse(style).with_value("shape", encoded).to_string()


# =============================================================================== validação
def _name(node: ET.Element) -> str:
    return f"<{node.tag}> “{node.get('title') or node.get('id') or 'sem nome'}”"


def _children(node: ET.Element, *allowed: str) -> list[ET.Element]:
    for child in node:
        if child.tag not in allowed:
            raise InvalidPackageError(f"{_name(node)}: elemento <{child.tag}> não esperado.")
    return list(node)


def _required(node: ET.Element, name: str) -> str:
    value = node.get(name, "").strip()
    if not value:
        raise InvalidPackageError(f"{_name(node)}: falta o atributo “{name}”.")
    return value


def _id(node: ET.Element) -> str:
    value = _required(node, "id")
    if not _ID.fullmatch(value):
        raise InvalidPackageError(f"{_name(node)}: id inválido “{value}” (use letras minúsculas sem acento, números, "
                                  "ponto, hífen e sublinhado).")
    return value


def _number(node: ET.Element, name: str, default: float | None) -> float:
    raw = node.get(name)
    if raw is None and default is not None:
        return default
    try:
        value = float(raw or "")
    except ValueError:
        value = math.nan
    if not abs(value) <= MAX_SIZE:  # também recusa NaN
        raise InvalidPackageError(f"{_name(node)}: “{name}” precisa ser um número de até {MAX_SIZE:g}.")
    return value


def _size(node: ET.Element, name: str, default: float | None = None) -> float:
    value = _number(node, name, default)
    if value <= 0:
        raise InvalidPackageError(f"{_name(node)}: “{name}” precisa ser maior que zero.")
    return value


def _unique(keys: list[str], what: str) -> None:
    repeated = {key.partition(":")[2] for key in keys if keys.count(key) > 1}
    if repeated:
        raise InvalidPackageError(f"Id de {what} repetido: {', '.join(sorted(repeated))}.")


# =============================================================================== pasta dos pacotes
class PackageFolder:
    """Guarda uma cópia de cada pacote importado, para carregar quando o app abrir."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def read(self, path: Path) -> PalettePackage:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise InvalidPackageError(f"Pacote grande demais (limite de {MAX_FILE_BYTES // 1_000_000} MB).")
        return loads(decode_text(path.read_bytes()))

    def save(self, package: PalettePackage, source: Path) -> None:
        data = source.read_bytes()
        self._folder.mkdir(parents=True, exist_ok=True)
        target = self._folder / f"pacote-{package.id}.xml"  # o prefixo evita nomes reservados do Windows
        tmp = target.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(target)

    def installed(self) -> list[Path]:
        return sorted(self._folder.glob("pacote-*.xml"))
