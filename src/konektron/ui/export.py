"""Exporta páginas do diagrama como imagem (PNG, JPG, JPEG) ou vetor (SVG)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtSvg import QSvgGenerator

from konektron.domain.model import DiagramPage
from konektron.ui.canvas.scene import DiagramScene

MARGIN = 16.0
MAX_PIXELS = 16384  # por lado: acima disso a imagem usa memória demais
JPEG_QUALITY = 95


class ExportError(Exception):
    """Mensagem pronta para mostrar ao usuário."""


class ExportFormat(StrEnum):
    PNG = "png"
    JPG = "jpg"
    JPEG = "jpeg"
    SVG = "svg"

    @property
    def label(self) -> str:
        return {"png": "PNG – imagem", "jpg": "JPG – imagem", "jpeg": "JPEG – imagem",
                "svg": "SVG – vetor (amplia sem perder qualidade)"}[self.value]

    @property
    def supports_transparency(self) -> bool:
        return self in (ExportFormat.PNG, ExportFormat.SVG)


@dataclass(frozen=True, slots=True)
class ExportOptions:
    format: ExportFormat
    scale: int = 2
    transparent: bool = False


def page_paths(base: Path, names: list[str]) -> list[Path]:
    """Um arquivo por página: ``nome-1-classes.png``, ``nome-2-circuito.png``…"""
    result = []
    for number, name in enumerate(names, start=1):
        slug = re.sub(r'[<>:"/\\|?*\x00-\x1f\s]+', "-", name).strip("-. ")[:60]
        result.append(base.with_name(f"{base.stem}-{number}" + (f"-{slug}" if slug else "") + base.suffix))
    return result


def export_page(page: DiagramPage, path: Path, options: ExportOptions, tokens: dict[str, str]) -> None:
    """Desenha a página inteira (sem grade, seleção ou destaque) e grava em ``path``."""
    if page.is_empty():
        raise ExportError(f"A página “{page.name}” está vazia: não há o que exportar.")
    scene = DiagramScene(tokens)
    scene.read_only = True
    scene.draw_background = False
    try:
        scene.set_page(page)
        area = scene.itemsBoundingRect().adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN)
        background = None if options.transparent and options.format.supports_transparency else _background(page)
        data = (_svg(scene, area, background, page.name) if options.format is ExportFormat.SVG
                else _raster(scene, area, background, options))
    finally:
        scene.clear()
        scene.deleteLater()
    path.write_bytes(data)


def _background(page: DiagramPage) -> QColor:
    color = QColor(page.model_attrs.get("background", ""))
    return color if color.isValid() and color.alpha() == 255 else QColor("#FFFFFF")


def _paint(painter: QPainter, scene: DiagramScene, target: QRectF, area: QRectF, background: QColor | None) -> None:
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                           | QPainter.RenderHint.SmoothPixmapTransform)
    if background is not None:
        painter.fillRect(target, background)
    scene.render(painter, target, area)
    painter.end()


def _raster(scene: DiagramScene, area: QRectF, background: QColor | None, options: ExportOptions) -> bytes:
    size = (area.size() * options.scale).toSize()
    if max(size.width(), size.height()) > MAX_PIXELS:
        raise ExportError(f"A imagem ficaria com {size.width()} × {size.height()} pixels (o limite é {MAX_PIXELS} por "
                          "lado). Escolha uma resolução menor ou exporte em SVG.")
    has_alpha = background is None
    image = QImage(size, QImage.Format.Format_ARGB32_Premultiplied if has_alpha else QImage.Format.Format_RGB32)
    if image.isNull():
        raise ExportError("Memória insuficiente para esta resolução. Escolha uma menor ou exporte em SVG.")
    image.fill(Qt.GlobalColor.transparent if has_alpha else Qt.GlobalColor.white)
    _paint(QPainter(image), scene, QRectF(image.rect()), area, background)
    dots = round(96 * options.scale / 0.0254)  # mantém o tamanho impresso em qualquer resolução
    image.setDotsPerMeterX(dots)
    image.setDotsPerMeterY(dots)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    is_png = options.format is ExportFormat.PNG
    if not image.save(buffer, "PNG" if is_png else "JPEG", -1 if is_png else JPEG_QUALITY):
        raise ExportError("Não foi possível gerar a imagem neste formato.")
    return bytes(buffer.data().data())


def _svg(scene: DiagramScene, area: QRectF, background: QColor | None, title: str) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    generator = QSvgGenerator()
    generator.setOutputDevice(buffer)
    generator.setResolution(96)
    target = QRectF(0, 0, area.width(), area.height())
    generator.setSize(QSize(round(area.width()), round(area.height())))
    generator.setViewBox(target)
    generator.setTitle(title)
    painter = QPainter()
    if not painter.begin(generator):
        raise ExportError("Não foi possível gerar o SVG.")
    _paint(painter, scene, target, area, background)
    return bytes(buffer.data().data())
