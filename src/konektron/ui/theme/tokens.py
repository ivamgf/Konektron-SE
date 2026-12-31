"""Design tokens do Konektron Design System (fonte única de cores, espaçamentos, raios e fontes).

Os nomes de espaçamento e raio são os do Figma. O arquivo ``app.qss`` usa estes tokens como
``{{nome}}``; a área de desenho também lê daqui as cores de destaque do fluxo.
"""

from __future__ import annotations

SPACING = {"xxxs": 2, "xxs": 4, "xs": 6, "sm": 8, "smd": 12, "md": 16, "mdl": 20, "lg": 24, "xl": 32, "xxxl": 40}
RADIUS = {"xxs": 2, "xs": 4, "sm": 8, "md": 16}
FONT = {"family": "Roboto", "size": 14, "size_small": 12, "size_h4": 16, "size_h2": 20, "size_display": 32}

# Marca e cabeçalho: iguais nos dois temas.
_BRAND: dict[str, str] = {
    "brand": "#019BCD",
    "brand_panel": "#008BBE",
    "brand_orange": "#FE7D05",
    "header_bg": "#212529",
    "header_field": "#343A40",
    "header_border": "#495057",
    "header_hover": "#343A40",
    "header_text": "#F8F9FA",
    "header_muted": "#ADB5BD",
    "header_disabled": "#6C757D",
    "accent": "#0D6EFD",
    "accent_hover": "#0B5ED7",
    "text_on_accent": "#FFFFFF",
    "page_bg": "#FFFFFF",  # a folha continua branca no tema escuro: o diagrama fica fiel ao draw.io
    "grid": "#EEF0F2",
    "flow_lit": "#0D6EFD",
    "flow_focus": "#FE7D05",
    "flow_glow": "#0D6EFD",
    "selection": "#0D6EFD",
}

LIGHT: dict[str, str] = {
    **_BRAND,
    "bg": "#F8F9FA",
    "surface": "#FFFFFF",
    "surface_alt": "#F8F9FA",
    "surface_hover": "#E9ECEF",
    "border": "#DEE2E6",
    "border_strong": "#CFD4D9",
    "text": "#212529",
    "text_muted": "#6C757D",
    "text_disabled": "#A9A9A9",
    "accent_text": "#0D6EFD",
    "accent_soft": "#CFE2FF",
    "success": "#198754",
    "warning": "#FFC107",
    "danger": "#DC3545",
    "focus_ring": "#86B7FE",
    "canvas_bg": "#E9ECEF",
    "toast_bg": "#212529",
    "toast_text": "#FFFFFF",
}

DARK: dict[str, str] = {
    **_BRAND,
    "bg": "#1C1C1C",
    "surface": "#262A2E",
    "surface_alt": "#2F3439",
    "surface_hover": "#363C42",
    "border": "#3B4147",
    "border_strong": "#4F565D",
    "text": "#F8F9FA",
    "text_muted": "#ADB5BD",
    "text_disabled": "#6C757D",
    "accent_text": "#6EA8FE",
    "accent_soft": "#1F3A63",
    "success": "#198754",
    "warning": "#FFC107",
    "danger": "#E4606D",
    "focus_ring": "#6EA8FE",
    "canvas_bg": "#141414",
    "toast_bg": "#F8F9FA",
    "toast_text": "#212529",
}


def tokens_for(theme: str) -> dict[str, str]:
    values = dict(DARK if theme == "dark" else LIGHT)
    values.update({f"space_{k}": str(v) for k, v in SPACING.items()})
    values.update({f"radius_{k}": str(v) for k, v in RADIUS.items()})
    values.update({f"font_{k}": str(v) for k, v in FONT.items()})
    return values
