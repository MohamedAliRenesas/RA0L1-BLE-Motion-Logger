"""Dark theme: Qt palette, a small stylesheet, and pyqtgraph defaults.

Call apply_theme(app) once, before creating any plot widgets: pyqtgraph reads
its background/foreground options when a PlotWidget is constructed.
"""

from __future__ import annotations

import pyqtgraph as pg
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

BG = "#1b1d21"  # window and plot background
PANEL = "#24272c"  # readout tiles, inputs
BORDER = "#353941"
TEXT = "#d7dae0"
MUTED = "#8b919a"

# Axis colours follow the usual RGB = XYZ convention.
AXIS_COLORS = {"x": "#ff6b6b", "y": "#51cf66", "z": "#4dabf7", "mag": "#e9ecef"}

OK = "#51cf66"
WARN = "#fcc419"
ERROR = "#ff6b6b"
MOTION = WARN  # header: "In motion"
STANDBY = "#9775fa"  # header: "Still (Software Standby)"

MONO = '"Cascadia Mono", Consolas, Menlo, monospace'

STYLESHEET = f"""
QWidget {{ font-size: 13px; }}
QFrame#tile {{
    background: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QLabel#tileName {{ font-size: 13px; font-weight: 600; }}
QLabel#tileValue {{ font-family: {MONO}; font-size: 34px; font-weight: 600; color: {TEXT}; }}
QLabel#tileUnit {{ font-size: 15px; color: {MUTED}; }}
QFrame#header {{
    background: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QLabel#headerTitle {{ font-size: 26px; font-weight: 700; color: {TEXT}; letter-spacing: 2px; }}
QLabel#headerSubtitle {{ font-size: 12px; color: {MUTED}; }}
QFrame#statusPill {{
    background: {BG};
    border: 1px solid {BORDER};
    border-radius: 16px;
}}
QLabel#pillText {{ font-size: 14px; font-weight: 600; }}
QLabel#clipBadge {{
    background: {WARN}; color: {BG};
    border-radius: 3px; padding: 0px 6px;
    font-size: 11px; font-weight: 700;
}}
QPushButton {{
    background: {PANEL}; color: {TEXT};
    border: 1px solid {BORDER}; border-radius: 5px;
    padding: 4px 16px;
}}
QPushButton:hover {{ border-color: {MUTED}; }}
QPushButton#pauseButton:checked {{ background: {WARN}; color: {BG}; border-color: {WARN}; }}
QPushButton#recordButton:checked {{ background: {ERROR}; color: {BG}; border-color: {ERROR}; }}
QStatusBar {{ background: {PANEL}; border-top: 1px solid {BORDER}; }}
QStatusBar QLabel {{ padding: 2px 10px; color: {TEXT}; }}
QStatusBar::item {{ border: none; }}
QComboBox, QCheckBox {{ color: {TEXT}; }}
"""


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")  # Fusion follows the palette fully on every OS

    pal = QPalette()
    bg, panel, text, muted = QColor(BG), QColor(PANEL), QColor(TEXT), QColor(MUTED)
    pal.setColor(QPalette.ColorRole.Window, bg)
    pal.setColor(QPalette.ColorRole.WindowText, text)
    pal.setColor(QPalette.ColorRole.Base, panel)
    pal.setColor(QPalette.ColorRole.AlternateBase, bg)
    pal.setColor(QPalette.ColorRole.Text, text)
    pal.setColor(QPalette.ColorRole.Button, panel)
    pal.setColor(QPalette.ColorRole.ButtonText, text)
    pal.setColor(QPalette.ColorRole.ToolTipBase, panel)
    pal.setColor(QPalette.ColorRole.ToolTipText, text)
    pal.setColor(QPalette.ColorRole.PlaceholderText, muted)
    pal.setColor(QPalette.ColorRole.Highlight, QColor(AXIS_COLORS["z"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(BG))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        pal.setColor(QPalette.ColorGroup.Disabled, role, muted)
    app.setPalette(pal)
    app.setStyleSheet(STYLESHEET)

    pg.setConfigOptions(antialias=True, background=BG, foreground=TEXT)
