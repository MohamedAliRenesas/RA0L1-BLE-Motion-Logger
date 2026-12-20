"""Write the chip logo as a Windows .ico file, for the .exe's file icon.

    python tools\\make_icon.py OUT.ico

Used by build_exe.ps1. The running app doesn't need the file: it draws its window icon
in code (ra0l1_viewer.ui.header.chip_icon). Each size is stored as a PNG inside the .ico,
which Windows Vista and later read natively, so no imaging library is needed.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

# This script lives in tools\; the ra0l1_viewer package is one folder up.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QBuffer, QByteArray, QIODevice  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from ra0l1_viewer.ui.header import ICON_SIZES, chip_pixmap  # noqa: E402


def png_bytes(size: int) -> bytes:
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    chip_pixmap(size).save(buf, "PNG")
    buf.close()
    return bytes(data)


def write_ico(path: Path, sizes: tuple[int, ...] = ICON_SIZES) -> None:
    images = [png_bytes(s) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(images))  # reserved, type 1 = icon, image count
    offset = len(header) + 16 * len(images)
    entries = b""
    for size, img in zip(sizes, images):
        dim = 0 if size >= 256 else size  # 0 means 256 in the directory entry
        # width, height, palette colours, reserved, colour planes, bits per pixel, bytes, offset
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(img), offset)
        offset += len(img)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + entries + b"".join(images))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python tools\\make_icon.py OUT.ico")
    app = QGuiApplication(sys.argv[:1])  # QPixmap needs a GUI application object
    write_ico(Path(sys.argv[1]))
