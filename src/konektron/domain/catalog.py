"""Tipos do catálogo da paleta (compartilhados pelos pacotes UML, dados, BPMN e circuitos)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Kind = Literal["vertex", "edge"]
MEMBER_HEIGHT = 26.0


@dataclass(frozen=True, slots=True)
class ChildSpec:
    """Filho de um elemento composto (ex.: atributo de classe, ícone de componente)."""

    style: str
    value: str = ""
    x: float = 0.0
    y: float = 0.0
    width: float = 0.0
    height: float = MEMBER_HEIGHT


@dataclass(frozen=True, slots=True)
class PaletteEntry:
    key: str
    title: str
    category: str
    kind: Kind
    style: str
    value: str = ""
    width: float = 120.0
    height: float = 60.0
    children: tuple[ChildSpec, ...] = field(default=())
    keywords: str = ""
    badge: str = ""  # texto curto mostrado só no ícone da paleta (ex.: "CPU")

    @property
    def is_edge(self) -> bool:
        return self.kind == "edge"


@dataclass(frozen=True, slots=True)
class PaletteCategory:
    key: str
    title: str


@dataclass(frozen=True, slots=True)
class DiagramType:
    key: str
    title: str
    group: str
    categories: tuple[str, ...]
    description: str


@dataclass(frozen=True, slots=True)
class PalettePackage:
    """Pacote importado: um tipo de diagrama com as próprias categorias e elementos."""

    id: str
    diagram: DiagramType
    categories: tuple[PaletteCategory, ...]
    entries: tuple[PaletteEntry, ...]
