"""Mode 1: rolling X/Y/Z accelerometer plot with live readouts."""

from __future__ import annotations

import time

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ra0l1_viewer.models import AccelFeed, BufferView, Hold, Point, connect_mask
from ra0l1_viewer.ui import theme

WINDOW_CHOICES_S = (5, 10, 30, 60)
DEFAULT_WINDOW_S = 10
FIXED_RANGE_G = 2.0
# Draw a dot on every point while the plot is sparse, so it's clear where the
# real samples are (~1-2 points/s with v0, ~8 with v1 while moving). Above this many visible points
# the dots would just clutter the plot and cost redraw time, so lines only.
SYMBOL_MAX_POINTS = 400
# Fetch a little history beyond the left edge so lines enter from the edge
# instead of starting mid-plot when points are seconds apart.
LEFT_MARGIN_S = 5.0


class ReadoutTile(QFrame):
    """A large number with a coloured axis name above it and a CLIP badge."""

    def __init__(self, name: str, color: str, signed: bool = True, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("tile")
        self._fmt = "{:+.3f}" if signed else "{:.3f}"
        self._clipped = False

        name_label = QLabel(name)
        name_label.setObjectName("tileName")
        name_label.setStyleSheet(f"color: {color};")
        self._badge = QLabel("CLIP")
        self._badge.setObjectName("clipBadge")
        self._badge.setToolTip("Sample pinned at the ±2 g full-scale limit")
        self._badge.setVisible(False)
        header = QHBoxLayout()
        header.addWidget(name_label)
        header.addStretch(1)
        header.addWidget(self._badge)

        self._value = QLabel("—")
        self._value.setObjectName("tileValue")
        self._value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        unit = QLabel("g")
        unit.setObjectName("tileUnit")
        row = QHBoxLayout()
        row.addWidget(self._value, 1)
        row.addWidget(unit, 0, Qt.AlignmentFlag.AlignBottom)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.addLayout(header)
        layout.addLayout(row)

    def set_value(self, value: float | None, clipped: bool = False) -> None:
        self._value.setText("—" if value is None else self._fmt.format(value))
        if clipped != self._clipped:  # restyle only on change
            self._clipped = clipped
            self._badge.setVisible(clipped)
            self._value.setStyleSheet(f"color: {theme.WARN};" if clipped else "")


class AccelView(QWidget):
    """Readout tiles, plot controls and the rolling plot.

    Data comes from an AccelFeed that the main window passes every advert to.
    refresh(now) is called by the main window's frame timer (~30 Hz), never per packet.

    While a v1 board is still it sends no new samples, so its resting values are
    drawn as dashed lines ("holds") without dots: known values, but not new samples.

    Pause freezes the plot and readouts so they can be inspected (drag to pan,
    wheel to zoom). The buffer keeps filling in the background, so nothing is
    lost, and Resume returns to the live view.
    """

    def __init__(self, feed: AccelFeed, parent: QWidget | None = None):
        super().__init__(parent)
        self._feed = feed
        self._buffer = feed.buffer
        self._window_s = DEFAULT_WINDOW_S
        self._symbols_on = True
        self._paused = False
        self._frozen: tuple[BufferView, list[Hold]] | None = None  # snapshot shown while paused
        self._frozen_now = 0.0

        # --- readouts ---
        self._tiles = {
            "x": ReadoutTile("X", theme.AXIS_COLORS["x"]),
            "y": ReadoutTile("Y", theme.AXIS_COLORS["y"]),
            "z": ReadoutTile("Z", theme.AXIS_COLORS["z"]),
            "mag": ReadoutTile("|a|", theme.AXIS_COLORS["mag"], signed=False),
        }
        tiles_row = QHBoxLayout()
        for tile in self._tiles.values():
            tiles_row.addWidget(tile)

        # --- controls ---
        # TabFocus: clicking a control doesn't take keyboard focus, so Space
        # keeps working as the pause shortcut.
        self._window_box = QComboBox()
        for s in WINDOW_CHOICES_S:
            self._window_box.addItem(f"{s} s", s)
        self._window_box.setCurrentIndex(WINDOW_CHOICES_S.index(DEFAULT_WINDOW_S))
        self._window_box.currentIndexChanged.connect(self._on_window_changed)

        self._auto_y = QCheckBox("Auto Y range")
        self._auto_y.toggled.connect(self._on_auto_y_toggled)
        self._show_mag = QCheckBox("Show |a|")
        self._show_mag.toggled.connect(self._on_show_mag_toggled)

        self._pause_button = QPushButton("Pause")
        self._pause_button.setObjectName("pauseButton")
        self._pause_button.setCheckable(True)
        self._pause_button.setToolTip(
            "Freeze the plot to inspect it: drag to pan, wheel to zoom.\n"
            "Data and CSV logging continue in the background. (Space)"
        )
        self._pause_button.toggled.connect(self._on_pause_toggled)

        for w in (self._window_box, self._auto_y, self._show_mag, self._pause_button):
            w.setFocusPolicy(Qt.FocusPolicy.TabFocus)

        self._controls = QHBoxLayout()
        self._controls.addWidget(QLabel("Window"))
        self._controls.addWidget(self._window_box)
        self._controls.addSpacing(16)
        self._controls.addWidget(self._auto_y)
        self._controls.addSpacing(16)
        self._controls.addWidget(self._show_mag)
        self._controls.addStretch(1)
        self._controls.addWidget(self._pause_button)

        # --- plot ---
        self._plot_widget = pg.PlotWidget()
        pi = self._plot_widget.getPlotItem()
        pi.showGrid(x=True, y=True, alpha=0.15)
        pi.setLabel("left", "acceleration", units="g")
        pi.setLabel("bottom", "time", units="s")
        for axis in ("left", "bottom"):
            pi.getAxis(axis).enableAutoSIPrefix(False)  # keep "g", never "mg"/"kg"
        # Live view scrolls itself, so mouse pan/zoom is only enabled while paused.
        pi.setMouseEnabled(x=False, y=False)
        pi.setMenuEnabled(False)
        pi.hideButtons()
        pi.setXRange(-self._window_s, 0, padding=0)
        self._plot_item = pi
        # Legend in one row at the bottom-left: the top edge is where clipped
        # +2 g samples sit, and -2 g is rarely reached.
        self._legend = pi.addLegend(
            offset=(10, -10), colCount=6, brush=pg.mkBrush(theme.BG + "d0"), pen=pg.mkPen(theme.BORDER)
        )

        self._curves: dict[str, pg.PlotDataItem] = {}
        for axis in ("x", "y", "z"):
            color = theme.AXIS_COLORS[axis]
            self._curves[axis] = pi.plot(
                name=axis.upper(),
                pen=pg.mkPen(color, width=2),
                symbol="o",
                symbolSize=6,
                symbolBrush=color,
                symbolPen=None,
            )
        mag_color = theme.AXIS_COLORS["mag"]
        self._curves["mag"] = pi.plot(
            name="|a|",
            pen=pg.mkPen(mag_color, width=1.5, style=Qt.PenStyle.DashLine),
            symbol="o",
            symbolSize=4,
            symbolBrush=mag_color,
            symbolPen=None,
        )
        self._curves["mag"].setVisible(False)
        self._legend.removeItem(self._curves["mag"])

        # Dashed lines while the board is still. |a| is always dashed, so its hold is dotted.
        self._hold_curves: dict[str, pg.PlotDataItem] = {}
        for axis in ("x", "y", "z", "mag"):
            style = Qt.PenStyle.DotLine if axis == "mag" else Qt.PenStyle.DashLine
            self._hold_curves[axis] = pi.plot(pen=pg.mkPen(theme.AXIS_COLORS[axis], width=1.5, style=style))
        # For the legend only: one neutral entry instead of one per axis.
        hold_key = pg.PlotDataItem(pen=pg.mkPen(theme.MUTED, width=1.5, style=Qt.PenStyle.DashLine))
        self._legend.addItem(hold_key, "still")

        # Rings around samples pinned at the int16 limit (on the clipped axis only).
        self._clip_marks = pg.ScatterPlotItem(
            symbol="o", size=15, pen=pg.mkPen(theme.WARN, width=2), brush=pg.mkBrush(None)
        )
        pi.addItem(self._clip_marks)
        self._legend.addItem(self._clip_marks, "clipped")
        self._apply_y_range()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)  # the main window sets the outer margins
        layout.addLayout(tiles_row)
        layout.addLayout(self._controls)
        layout.addWidget(self._plot_widget, 1)

    # --- called by the main window ------------------------------------------

    def add_control(self, widget: QWidget) -> None:
        """Append a widget to the right end of the controls row."""
        widget.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self._controls.addWidget(widget)

    def toggle_pause(self) -> None:
        self._pause_button.toggle()

    def is_paused(self) -> bool:
        return self._paused

    def refresh(self, now: float) -> None:
        """Redraw from the buffer. x axis is seconds relative to now (0 = now)."""
        if self._paused:
            return
        t_min = now - self._window_s - LEFT_MARGIN_S
        # Cut holds at the left edge too: a dashed line from an hour ago is slow to draw.
        holds = [h._replace(t0=max(h.t0, t_min)) for h in self._feed.holds(now) if h.t1 > t_min]
        self._draw(self._buffer.view(t_min=t_min), holds, now)
        self._show_readout(self._buffer.latest())

    # --- drawing -------------------------------------------------------------

    def _draw(self, v: BufferView, holds: list[Hold], now: float) -> None:
        x = v.t - now

        want_symbols = np.count_nonzero(x >= -self._window_s) <= SYMBOL_MAX_POINTS
        if want_symbols != self._symbols_on:
            self._symbols_on = want_symbols
            for curve in self._curves.values():
                curve.setSymbol("o" if want_symbols else None)

        # Break lines where gap_before is set (no signal for > 5 s, board reset, end of a hold).
        connect = connect_mask(v.gap_before)
        for i, axis in enumerate("xyz"):
            self._curves[axis].setData(x, v.xyz[:, i], connect=connect)
        if self._show_mag.isChecked():
            self._curves["mag"].setData(x, np.linalg.norm(v.xyz, axis=1), connect=connect)

        # Each hold is one flat line: two points, joined in pairs.
        hold_x = np.array([t - now for h in holds for t in (h.t0, h.t1)])
        hold_y = np.repeat(np.array([h.xyz for h in holds]).reshape(-1, 3), 2, axis=0)
        for i, axis in enumerate("xyz"):
            self._hold_curves[axis].setData(hold_x, hold_y[:, i], connect="pairs")
        if self._show_mag.isChecked():
            self._hold_curves["mag"].setData(hold_x, np.linalg.norm(hold_y, axis=1), connect="pairs")

        rows, cols = np.nonzero(v.clipped)
        self._clip_marks.setData(x=x[rows], y=v.xyz[rows, cols])

    def _show_readout(self, p: Point | None) -> None:
        if p is None:
            for tile in self._tiles.values():
                tile.set_value(None)
            return
        cx, cy, cz = p.clipped
        self._tiles["x"].set_value(p.x, cx)
        self._tiles["y"].set_value(p.y, cy)
        self._tiles["z"].set_value(p.z, cz)
        self._tiles["mag"].set_value(float(np.sqrt(p.x * p.x + p.y * p.y + p.z * p.z)))

    # --- control handlers ----------------------------------------------------

    def _on_window_changed(self, _index: int) -> None:
        self._window_s = self._window_box.currentData()
        self._plot_item.setXRange(-self._window_s, 0, padding=0)
        if self._paused:
            self._draw(*self._frozen, self._frozen_now)  # symbol density may change

    def _on_auto_y_toggled(self, _checked: bool) -> None:
        self._apply_y_range()

    def _apply_y_range(self) -> None:
        if self._auto_y.isChecked():
            self._plot_item.enableAutoRange(axis="y", enable=True)
        else:
            self._plot_item.disableAutoRange(axis="y")
            self._plot_item.setYRange(-FIXED_RANGE_G, FIXED_RANGE_G, padding=0.05)

    def _on_show_mag_toggled(self, checked: bool) -> None:
        curve = self._curves["mag"]
        curve.setVisible(checked)
        if checked:
            self._legend.addItem(curve, "|a|")
            if self._paused:
                self._draw(*self._frozen, self._frozen_now)
        else:
            self._legend.removeItem(curve)
            curve.setData([], [], connect="auto")
            self._hold_curves["mag"].setData([], [], connect="auto")

    def _on_pause_toggled(self, paused: bool) -> None:
        self._paused = paused
        pi = self._plot_item
        self._pause_button.setText("Resume" if paused else "Pause")
        if paused:
            # Snapshot the whole buffer (not just the window) so it can be
            # panned back through; x = 0 is the moment of pausing.
            self._frozen_now = time.perf_counter()
            self._frozen = (self._buffer.view(), self._feed.holds(self._frozen_now))
            self._draw(*self._frozen, self._frozen_now)
            pi.setLabel("bottom", "time before pause", units="s")
            pi.setMouseEnabled(x=True, y=True)
        else:
            self._frozen = None
            pi.setLabel("bottom", "time", units="s")
            pi.setMouseEnabled(x=False, y=False)
            pi.setXRange(-self._window_s, 0, padding=0)
            self._apply_y_range()
