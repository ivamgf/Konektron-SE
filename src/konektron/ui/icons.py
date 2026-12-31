"""Ícones: marca do Konektron e ícones Bootstrap (do design system) pintados na cor do tema."""

from __future__ import annotations

from importlib import resources

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QFontDatabase, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_ASSETS = resources.files("konektron.assets")
_SIZES = (16, 20, 24, 32, 40)


def app_icon() -> QIcon:
    """Ícone do Konektron SE (sempre o próprio, nunca o do Python)."""
    icon = QIcon()
    for name in ("konektron.ico", "konektron.png"):
        icon.addFile(str(_ASSETS.joinpath(name)))
    return icon


def brand_logo() -> QPixmap:
    """Logomarca completa (fundo no azul da marca, token ``brand_panel``)."""
    return QPixmap(str(_ASSETS.joinpath("konektron_logo.png")))


def load_fonts() -> None:
    """Registra a Roboto, fonte do design system."""
    for name in ("Regular", "Medium", "Bold"):
        QFontDatabase.addApplicationFont(str(_ASSETS.joinpath("fonts", f"Roboto-{name}.ttf")))


def asset_url(name: str) -> str:
    """Caminho de um ícone para usar no QSS."""
    return str(_ASSETS.joinpath("icons", name)).replace("\\", "/")


def themed_icon(name: str, color: str, disabled: str) -> QIcon:
    svg = _ASSETS.joinpath("icons", f"{name}.svg").read_text(encoding="utf-8")
    icon = QIcon()
    for mode, tint in ((QIcon.Mode.Normal, color), (QIcon.Mode.Disabled, disabled)):
        renderer = QSvgRenderer(QByteArray(svg.replace("currentColor", tint).encode("utf-8")))
        for size in _SIZES:
            pixmap = QPixmap(size, size)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            renderer.render(painter, QRectF(0, 0, size, size))
            painter.end()
            icon.addPixmap(pixmap, mode)
    return icon
