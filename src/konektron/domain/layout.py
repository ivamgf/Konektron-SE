"""Layouts automáticos usados pelo draw.io que o Konektron SE precisa reproduzir."""

from __future__ import annotations

from konektron.domain.model import Cell, DiagramPage, Geometry

DEFAULT_START_SIZE = 26.0


def is_stack_container(cell: Cell) -> bool:
    return cell.vertex and cell.style.get("childLayout") == "stackLayout"


def apply_stack_layout(page: DiagramPage, container_id: str) -> None:
    """Empilha os filhos de uma classe (atributos, separador, métodos).

    Reproduz o ``stackLayout`` vertical do draw.io: cada filho ocupa toda a largura,
    um abaixo do outro, começando abaixo do cabeçalho (``startSize``). Com
    ``resizeParent=1`` a altura da classe acompanha o conteúdo.
    """
    container = page.get(container_id)
    if not is_stack_container(container) or container.geometry is None:
        return
    style = container.style
    horizontal_stack = style.flag("horizontalStack", default=False)
    start = style.float("startSize", DEFAULT_START_SIZE)
    margin_bottom = style.float("marginBottom", 0.0)
    geo = container.geometry
    if horizontal_stack:
        x = 0.0
        for child in page.children_of(container_id):
            if not child.vertex:
                continue
            cg = child.geometry or Geometry()
            child.geometry = cg
            cg.x, cg.y, cg.height = x, start, max(geo.height - start, 0.0)
            x += cg.width
        return
    y = start
    for child in page.children_of(container_id):
        if not child.vertex:
            continue
        cg = child.geometry or Geometry()
        child.geometry = cg
        cg.x = 0.0
        cg.y = y
        cg.width = geo.width
        y += cg.height
    if style.flag("resizeParent", default=True) and y > start:
        geo.height = y + margin_bottom
