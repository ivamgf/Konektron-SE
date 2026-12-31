"""Gera ``konektron.ico`` (16 a 256 px) a partir de ``konektron.png`` (512 px, ícone do design system).

Uso:  python scripts/make_icon.py
"""

from __future__ import annotations

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage

ASSETS = Path(__file__).resolve().parents[1] / "src" / "konektron" / "assets"
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def bitmap(image: QImage) -> bytes:
    """Imagem no formato DIB de 32 bits (o mais compatível para tamanhos pequenos)."""
    size = image.width()
    rows = [bytes(image.constScanLine(y))[: size * 4] for y in range(size)]
    mask = bytes(((size + 31) // 32) * 4 * size)
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, size * size * 4 + len(mask), 0, 0, 0, 0)
    return header + b"".join(reversed(rows)) + mask


def png(image: QImage) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data().data())


def main() -> None:
    source = QImage(str(ASSETS / "konektron.png"))
    if source.isNull():
        raise SystemExit("konektron.png não encontrado.")
    parts = []
    for size in SIZES:
        scaled = source.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation)
        scaled = scaled.convertToFormat(QImage.Format.Format_ARGB32)
        parts.append(png(scaled) if size >= 256 else bitmap(scaled))
    offset = 6 + 16 * len(SIZES)
    directory = struct.pack("<HHH", 0, 1, len(SIZES))
    for size, data in zip(SIZES, parts, strict=True):
        directory += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    (ASSETS / "konektron.ico").write_bytes(directory + b"".join(parts))


if __name__ == "__main__":
    main()
