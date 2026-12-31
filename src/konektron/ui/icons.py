"""Ícone do aplicativo desenhado em código (nós conectados, com um em destaque)."""

from __future__ import annotations

from importlib import resources

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap


def _draw(size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 64.0
    gradient = QLinearGradient(0, 0, size, size)
    gradient.setColorAt(0, QColor("#6D5EF5"))
    gradient.setColorAt(1, QColor("#3B2DB0"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(gradient))
    p.drawRoundedRect(QRectF(2 * s, 2 * s, 60 * s, 60 * s), 14 * s, 14 * s)
    nodes = [QPointF(18 * s, 20 * s), QPointF(46 * s, 18 * s), QPointF(32 * s, 44 * s), QPointF(16 * s, 46 * s)]
    p.setPen(QPen(QColor(255, 255, 255, 200), 3.2 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for a, b in ((0, 1), (1, 2), (0, 2), (2, 3)):
        p.drawLine(nodes[a], nodes[b])
    p.setPen(Qt.PenStyle.NoPen)
    for index, node in enumerate(nodes):
        p.setBrush(QBrush(QColor("#F2994A") if index == 2 else QColor("#FFFFFF")))
        radius = (7.5 if index == 2 else 5.5) * s
        p.drawEllipse(node, radius, radius)
    p.end()
    return pixmap


def app_icon() -> QIcon:
    """Ícone do Konektron SE (sempre o próprio, nunca o do Python)."""
    icon = QIcon()
    assets = resources.files("konektron.assets")
    for name in ("konektron.ico", "konektron.png"):
        try:
            resource = assets.joinpath(name)
            if resource.is_file():
                icon.addFile(str(resource))
        except (FileNotFoundError, OSError):
            continue
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        icon.addPixmap(_draw(size))
    return icon
