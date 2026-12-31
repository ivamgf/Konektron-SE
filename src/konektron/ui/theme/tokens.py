"""Design tokens do Konektron SE (fonte única de cores, espaçamentos, raios e fontes).

O arquivo ``app.qss`` usa estes tokens como ``{{nome}}``; a área de desenho também
lê daqui as cores de destaque do fluxo.
"""

from __future__ import annotations

SPACING = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 24, "xxl": 32}
RADIUS = {"sm": 6, "md": 8, "lg": 12}
FONT = {"family": "Segoe UI", "size": 13, "size_small": 12, "size_title": 20, "size_hero": 28}

LIGHT: dict[str, str] = {
    "bg": "#F6F7FB",
    "surface": "#FFFFFF",
    "surface_alt": "#F0F2F8",
    "surface_hover": "#E9ECF5",
    "border": "#DDE1EC",
    "border_strong": "#C5CBDA",
    "text": "#1B1F2A",
    "text_muted": "#5F6779",
    "text_on_accent": "#FFFFFF",
    "accent": "#5B4BDB",
    "accent_hover": "#4A3BC4",
    "accent_soft": "#ECE9FF",
    "success": "#1E8E5A",
    "warning": "#B7791F",
    "danger": "#C53030",
    "focus_ring": "#7C6CF0",
    "canvas_bg": "#E9ECF3",
    "page_bg": "#FFFFFF",
    "grid": "#EEF0F5",
    "flow_lit": "#5B4BDB",
    "flow_focus": "#F2994A",
    "flow_glow": "#5B4BDB",
    "selection": "#2F80ED",
    "toast_bg": "#1B1F2A",
    "toast_text": "#FFFFFF",
}

DARK: dict[str, str] = {
    "bg": "#14161C",
    "surface": "#1C1F27",
    "surface_alt": "#232733",
    "surface_hover": "#2B3040",
    "border": "#2E3342",
    "border_strong": "#3D4458",
    "text": "#E7E9F0",
    "text_muted": "#A0A7B8",
    "text_on_accent": "#FFFFFF",
    "accent": "#8B7CFF",
    "accent_hover": "#A194FF",
    "accent_soft": "#2C2850",
    "success": "#48BB78",
    "warning": "#ECC94B",
    "danger": "#FC8181",
    "focus_ring": "#A194FF",
    "canvas_bg": "#0F1116",
    "page_bg": "#FFFFFF",  # a folha continua branca: o diagrama fica fiel ao draw.io
    "grid": "#EEF0F5",
    "flow_lit": "#6D5EF5",
    "flow_focus": "#F2994A",
    "flow_glow": "#6D5EF5",
    "selection": "#2F80ED",
    "toast_bg": "#E7E9F0",
    "toast_text": "#14161C",
}


def tokens_for(theme: str) -> dict[str, str]:
    palette = DARK if theme == "dark" else LIGHT
    values = dict(palette)
    values.update({f"space_{k}": str(v) for k, v in SPACING.items()})
    values.update({f"radius_{k}": str(v) for k, v in RADIUS.items()})
    values.update({f"font_{k}": str(v) for k, v in FONT.items()})
    return values
