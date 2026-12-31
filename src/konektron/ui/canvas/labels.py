"""Renderização dos textos (rótulos) das células, com HTML simples como no draw.io."""

from __future__ import annotations

import html
import re

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt
from PySide6.QtGui import (
    QAbstractTextDocumentLayout,
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPalette,
    QTextDocument,
    QTextOption,
)

from konektron.domain.style import Style
from konektron.ui.canvas.shapes import parse_color

DEFAULT_FONT_SIZE = 12.0
DEFAULT_FONT_FAMILY = "Helvetica"
_TAGS = re.compile(r"<[^>]+>")
_BREAKS = re.compile(r"<\s*(br|/div|/p|/li)\s*/?>", re.IGNORECASE)


def plain_text(label: str, is_html: bool) -> str:
    """Texto puro de um rótulo (para busca, listas e edição)."""
    if not is_html:
        return label
    text = _BREAKS.sub("\n", label)
    text = _TAGS.sub("", text)
    return html.unescape(text).replace("\xa0", " ").strip()


def to_html(text: str) -> str:
    """Converte texto digitado (com quebras de linha) para o HTML usado pelo draw.io."""
    return "<br>".join(html.escape(line, quote=False) for line in text.split("\n"))


class Label:
    """Um rótulo pronto para desenhar (o QTextDocument fica em cache)."""

    def __init__(self, text: str, style: Style, is_html: bool) -> None:
        self.style = style
        self.text = text
        self.doc = QTextDocument()
        self.doc.setDocumentMargin(0)
        font = QFont(style.get("fontFamily") or DEFAULT_FONT_FAMILY)
        font.setPixelSize(max(1, round(style.float("fontSize", DEFAULT_FONT_SIZE))))
        font_style = int(style.float("fontStyle", 0))
        font.setBold(bool(font_style & 1))
        font.setItalic(bool(font_style & 2))
        font.setUnderline(bool(font_style & 4))
        font.setStrikeOut(bool(font_style & 8))
        self.doc.setDefaultFont(font)
        option = QTextOption()
        option.setAlignment(
            {
                "left": Qt.AlignmentFlag.AlignLeft,
                "right": Qt.AlignmentFlag.AlignRight,
            }.get(style.get("align") or "center", Qt.AlignmentFlag.AlignHCenter)
        )
        self.wrap = style.get("whiteSpace") == "wrap"
        option.setWrapMode(
            QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere if self.wrap else QTextOption.WrapMode.NoWrap
        )
        self.doc.setDefaultTextOption(option)
        if is_html:
            self.doc.setHtml(text)
        else:
            self.doc.setPlainText(text)
        self.empty = not text.strip()

    # ------------------------------------------------------------------ geometria
    def area(self, shape_rect: QRectF, label_rect: QRectF) -> QRectF:
        """Área disponível para o texto, considerando posição externa e espaçamentos."""
        s = self.style
        r = QRectF(label_rect)
        vpos = s.get("verticalLabelPosition")
        hpos = s.get("labelPosition")
        if vpos == "bottom":
            r = QRectF(shape_rect.left(), shape_rect.bottom(), shape_rect.width(), shape_rect.height())
        elif vpos == "top":
            r = QRectF(shape_rect.left(), shape_rect.top() - shape_rect.height(), shape_rect.width(),
                       shape_rect.height())
        if hpos == "right":
            r.translate(shape_rect.width(), 0)
        elif hpos == "left":
            r.translate(-shape_rect.width(), 0)
        spacing = s.float("spacing", 2.0)
        return r.adjusted(
            spacing + s.float("spacingLeft", 0.0),
            spacing + s.float("spacingTop", 0.0),
            -(spacing + s.float("spacingRight", 0.0)),
            -(spacing + s.float("spacingBottom", 0.0)),
        )

    def layout(self, area: QRectF) -> QRectF:
        """Retângulo ocupado pelo texto dentro da área (já alinhado)."""
        vertical = not self.style.flag("horizontal", True) and self.style.shape == "swimlane"
        width = area.height() if vertical else area.width()
        height = area.width() if vertical else area.height()
        if self.wrap:
            self.doc.setTextWidth(max(width, 1.0))
        else:
            self.doc.setTextWidth(-1)
            natural = self.doc.idealWidth()
            self.doc.setTextWidth(max(natural, width) if natural <= width else natural)
        size: QSizeF = self.doc.size()
        valign = self.style.get("verticalAlign") or "middle"
        if valign == "top":
            top = 0.0
        elif valign == "bottom":
            top = height - size.height()
        else:
            top = (height - size.height()) / 2
        doc_width = size.width()
        if not self.wrap and doc_width > width:
            align = self.style.get("align") or "center"
            left = {"left": 0.0, "right": width - doc_width}.get(align, (width - doc_width) / 2)
        else:
            left = 0.0
        if vertical:
            return QRectF(area.left() + top, area.bottom() - left - doc_width, size.height(), doc_width)
        return QRectF(area.left() + left, area.top() + top, doc_width, size.height())

    def bounds(self, shape_rect: QRectF, label_rect: QRectF) -> QRectF:
        if self.empty:
            return QRectF()
        return self.layout(self.area(shape_rect, label_rect)).adjusted(-2, -2, 2, 2)

    # ------------------------------------------------------------------ desenho
    def paint(
        self,
        painter: QPainter,
        shape_rect: QRectF,
        label_rect: QRectF,
        color: QColor,
        background: QColor | None = None,
    ) -> None:
        if self.empty:
            return
        area = self.area(shape_rect, label_rect)
        placed = self.layout(area)
        vertical = not self.style.flag("horizontal", True) and self.style.shape == "swimlane"
        painter.save()
        bg = background if background is not None else parse_color(self.style.get("labelBackgroundColor"), "none")
        if bg is not None:
            painter.fillRect(placed.adjusted(-2, -1, 2, 1), QBrush(bg))
        if self.style.get("overflow") in ("hidden", "fill"):
            painter.setClipRect(area.adjusted(-2, -2, 2, 2))
        if vertical:
            painter.translate(placed.left(), placed.bottom())
            painter.rotate(-90)
        else:
            painter.translate(placed.topLeft())
        context = QAbstractTextDocumentLayout.PaintContext()
        palette = QPalette()
        palette.setColor(QPalette.ColorRole.Text, color)
        context.palette = palette
        self.doc.documentLayout().draw(painter, context)
        painter.restore()

    # ------------------------------------------------------------------ rótulos de arestas
    def rect_at(self, anchor: QPointF) -> QRectF:
        """Retângulo do texto ancorado num ponto (usado nos rótulos de ligações)."""
        if self.empty:
            return QRectF(anchor, QSizeF(0, 0))
        self.doc.setTextWidth(-1)
        self.doc.setTextWidth(self.doc.idealWidth())
        size = self.doc.size()
        valign = self.style.get("verticalAlign") or "middle"
        if valign == "bottom":
            top = anchor.y() - size.height() - 2
        elif valign == "top":
            top = anchor.y() + 2
        else:
            top = anchor.y() - size.height() / 2
        return QRectF(anchor.x() - size.width() / 2, top, size.width(), size.height())

    def paint_in(self, painter: QPainter, rect: QRectF, color: QColor, background: QColor | None) -> None:
        if self.empty:
            return
        painter.save()
        if background is not None:
            painter.fillRect(rect.adjusted(-3, -1, 3, 1), QBrush(background))
        painter.translate(rect.topLeft())
        context = QAbstractTextDocumentLayout.PaintContext()
        palette = QPalette()
        palette.setColor(QPalette.ColorRole.Text, color)
        context.palette = palette
        self.doc.documentLayout().draw(painter, context)
        painter.restore()
