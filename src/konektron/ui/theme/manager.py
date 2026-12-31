"""Aplica o tema (claro/escuro) em tempo de execução."""

from __future__ import annotations

import re
from importlib import resources

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication

from konektron.ui.icons import asset_url
from konektron.ui.theme.tokens import FONT, tokens_for

_QSS_ICONS = {"check": "check-white", "chevron": "chevron-gray", "chevron_light": "chevron-light"}
_TOKEN = re.compile(r"\{\{(\w+)\}\}")


class ThemeManager(QObject):
    themeChanged = Signal(str)

    def __init__(self, app: QApplication) -> None:
        super().__init__(app)
        self._app = app
        self._theme = "light"
        self._template = resources.files("konektron.ui.theme").joinpath("app.qss").read_text(encoding="utf-8")

    @property
    def theme(self) -> str:
        return self._theme

    @property
    def tokens(self) -> dict[str, str]:
        return tokens_for(self._theme)

    def color(self, token: str) -> QColor:
        return QColor(self.tokens[token])

    def apply(self, theme: str) -> None:
        self._theme = "dark" if theme == "dark" else "light"
        tokens = self.tokens | {f"icon_{k}": asset_url(f"{v}.svg") for k, v in _QSS_ICONS.items()}
        qss = _TOKEN.sub(lambda m: tokens.get(m.group(1), m.group(0)), self._template)
        self._app.setStyle("Fusion")
        self._app.setPalette(self._palette(tokens))
        font = QFont([str(FONT["family"]), "Segoe UI"])
        font.setPixelSize(FONT["size"])
        self._app.setFont(font)
        self._app.setStyleSheet(qss)
        self.themeChanged.emit(self._theme)

    def toggle(self) -> str:
        self.apply("light" if self._theme == "dark" else "dark")
        return self._theme

    @staticmethod
    def _palette(t: dict[str, str]) -> QPalette:
        p = QPalette()
        p.setColor(QPalette.ColorRole.Window, QColor(t["bg"]))
        p.setColor(QPalette.ColorRole.WindowText, QColor(t["text"]))
        p.setColor(QPalette.ColorRole.Base, QColor(t["surface"]))
        p.setColor(QPalette.ColorRole.AlternateBase, QColor(t["surface_alt"]))
        p.setColor(QPalette.ColorRole.Text, QColor(t["text"]))
        p.setColor(QPalette.ColorRole.Button, QColor(t["surface_alt"]))
        p.setColor(QPalette.ColorRole.ButtonText, QColor(t["text"]))
        p.setColor(QPalette.ColorRole.Highlight, QColor(t["accent"]))
        p.setColor(QPalette.ColorRole.HighlightedText, QColor(t["text_on_accent"]))
        p.setColor(QPalette.ColorRole.ToolTipBase, QColor(t["toast_bg"]))
        p.setColor(QPalette.ColorRole.ToolTipText, QColor(t["toast_text"]))
        p.setColor(QPalette.ColorRole.PlaceholderText, QColor(t["text_muted"]))
        return p
