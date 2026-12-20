"""Main window: wires a packet source (BLE scanner or simulator) to the models and views."""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Slot
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QLabel, QMainWindow, QMessageBox, QPushButton, QVBoxLayout, QWidget

from ra0l1_viewer.csv_logger import CsvLogger, new_log_path
from ra0l1_viewer.models import AccelBuffer, LinkStats, MotionTracker
from ra0l1_viewer.protocol import AccelPacket, Advert, NoDataPacket
from ra0l1_viewer.ui import theme
from ra0l1_viewer.ui.accel_view import AccelView
from ra0l1_viewer.ui.header import HeaderBar

FRAME_MS = 33  # ~30 Hz redraw


class MainWindow(QMainWindow):
    """Receives adverts from `source`, keeps the models, redraws on a timer.

    `source` is a BleScanner or Simulator: anything with advert_received(object),
    status_changed(str, str), start() and stop(). CSV files go to `log_dir`.
    """

    def __init__(self, source: QObject, source_name: str, log_dir: Path):
        super().__init__()
        self.setWindowTitle("RA0L1 Motion Viewer")
        self.resize(1200, 760)

        self._source = source
        self._source_state = "starting"
        self._source_detail = ""
        self._waiting_for_imu = False  # board sends the all-0xFF placeholder
        self._unknown_payloads = 0
        self._last_point_t: float | None = None
        self._break_next = False  # start a new line segment at the next point

        self._log_dir = log_dir
        self._logger: CsvLogger | None = None
        self._last_log: tuple[Path, int] | None = None  # (path, rows) of the last file

        self.buffer = AccelBuffer()
        self.stats = LinkStats()
        self.motion = MotionTracker()

        # Header on top, plot view below. Margins live here (the view has none)
        # so the header and the readout tiles line up.
        self.header = HeaderBar()
        self.accel_view = AccelView(self.buffer)
        central = QWidget()
        column = QVBoxLayout(central)
        column.setContentsMargins(12, 12, 12, 6)
        column.setSpacing(10)
        column.addWidget(self.header)
        column.addWidget(self.accel_view, 1)
        self.setCentralWidget(central)

        self._record_button = QPushButton("Record CSV")
        self._record_button.setObjectName("recordButton")
        self._record_button.setCheckable(True)
        self._record_button.setToolTip(f"Log every received advert to a new CSV file in\n{log_dir}")
        self._record_button.toggled.connect(self._on_record_toggled)
        self.accel_view.add_control(self._record_button)

        # Space toggles pause from anywhere in the window.
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, activated=self.accel_view.toggle_pause)

        # Status bar: one label per field, left to right.
        self._state_label = QLabel()
        self._rssi_label = QLabel()
        self._rate_label = QLabel()
        self._age_label = QLabel()
        self._version_label = QLabel()
        self._log_label = QLabel()
        bar = self.statusBar()
        bar.setSizeGripEnabled(False)
        for label in (self._state_label, self._rssi_label, self._rate_label,
                      self._age_label, self._version_label, self._log_label):
            bar.addWidget(label)
        bar.addPermanentWidget(QLabel(source_name))
        self._state_color = ""
        self._log_color = ""

        # Signals from the source. These are bound methods of this window, so
        # when the BLE worker thread emits, Qt queues the call onto the GUI thread.
        source.advert_received.connect(self.on_advert)
        source.status_changed.connect(self.on_source_status)

        # Redraw on a timer, not per packet: packets can arrive in bursts and
        # repainting the plot for each one would waste time.
        self._frame_timer = QTimer(self)
        self._frame_timer.setInterval(FRAME_MS)
        self._frame_timer.timeout.connect(self._on_frame)
        self._frame_timer.start()
        self._on_frame()

    # --- slots (always run on the GUI thread) ---------------------------------

    @Slot(object)
    def on_advert(self, adv: Advert) -> None:
        payload = adv.payload
        version = None
        if isinstance(payload, AccelPacket):
            version = payload.version
            self._waiting_for_imu = False
            times = payload.sample_times(adv.t)
            # Don't join this point to the previous one if the signal was lost
            # for longer than the "no signal" timeout, or the board restarted.
            # (v1: also break when seq_delta(prev_seq, seq) > 1.)
            gap = self._break_next or (
                self._last_point_t is not None and times[0] - self._last_point_t > self.stats.timeout
            )
            for i, (t, sample) in enumerate(zip(times, payload.samples)):
                gx, gy, gz = sample.g
                self.buffer.append(t, gx, gy, gz, clipped=sample.clipped, gap_before=(gap and i == 0))
            self._last_point_t = times[-1]
            self._break_next = False
        elif isinstance(payload, NoDataPacket):
            version = payload.version
            self._waiting_for_imu = True
            self._break_next = True  # placeholder = board (re)started
        else:
            self._unknown_payloads += 1
        self.stats.record(adv.t, adv.rssi, version)
        self.motion.update(adv)

        if self._logger is not None:
            try:
                self._logger.write(adv)
            except OSError as e:  # e.g. disk full, file removed
                self._record_button.setChecked(False)
                QMessageBox.warning(self, "Recording stopped", f"Could not write to the CSV file:\n{e}")

    @Slot(str, str)
    def on_source_status(self, state: str, detail: str) -> None:
        self._source_state = state
        self._source_detail = detail

    # --- recording -----------------------------------------------------------

    def _on_record_toggled(self, recording: bool) -> None:
        if recording:
            path = new_log_path(self._log_dir)
            try:
                self._logger = CsvLogger(path)
            except OSError as e:
                self._record_button.setChecked(False)  # re-enters with False; nothing to close
                QMessageBox.warning(self, "Can't start recording", f"{path}\n\n{e}")
                return
            self._record_button.setText("Stop recording")
        else:
            if self._logger is not None:
                self._last_log = (self._logger.path, self._logger.rows)
                self._logger.close()
                self._logger = None
            self._record_button.setText("Record CSV")

    # --- frame timer ---------------------------------------------------------

    def _on_frame(self) -> None:
        now = time.perf_counter()
        self.accel_view.refresh(now)
        self._update_status(now)

    def _update_status(self, now: float) -> None:
        s = self.stats
        receiving = False  # header: adverts arriving within the no-signal timeout
        if self._source_state == "error":
            text, color = f"● Bluetooth error: {self._source_detail} (retrying)", theme.ERROR
        elif self._source_state in ("starting", "stopped"):
            text, color = f"● {self._source_state}", theme.MUTED
        else:
            link = s.state(now)
            if link == LinkStats.SCANNING:
                text, color = "● scanning for RA0L1…", theme.WARN
            elif link == LinkStats.RECEIVING:
                receiving = True
                text, color = "● receiving", theme.OK
                if self._waiting_for_imu:
                    text += " (no IMU sample yet)"
            else:
                text, color = f"● no signal for {s.age(now):.0f} s", theme.ERROR
        self.header.set_status(receiving, self.motion.state)
        self._state_label.setText(text)
        if color != self._state_color:
            self._state_color = color
            self._state_label.setStyleSheet(f"color: {color};")

        self._rssi_label.setText(f"RSSI {s.last_rssi} dBm" if s.last_rssi is not None else "RSSI —")
        self._rate_label.setText(f"{s.rate(now):.1f} pkt/s")
        age = s.age(now)
        self._age_label.setText(f"last {age:.1f} s ago" if age is not None else "last —")
        if s.last_version is not None:
            version_text = f"payload v{s.last_version}"
        else:
            version_text = "payload —"
        if self._unknown_payloads:
            version_text += f" ({self._unknown_payloads} unknown)"
        self._version_label.setText(version_text)

        if self._logger is not None:
            log_text, log_color = f"● REC {self._logger.path.name} · {self._logger.rows} rows", theme.ERROR
            self._log_label.setToolTip(str(self._logger.path))
        elif self._last_log is not None:
            path, rows = self._last_log
            log_text, log_color = f"saved {path.name} ({rows} rows)", theme.MUTED
            self._log_label.setToolTip(str(path))
        else:
            log_text, log_color = "", ""
        self._log_label.setText(log_text)
        self._log_label.setVisible(bool(log_text))
        if log_color != self._log_color:
            self._log_color = log_color
            self._log_label.setStyleSheet(f"color: {log_color};" if log_color else "")

    # --- shutdown ------------------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:
        self._frame_timer.stop()
        self._source.stop()
        if self._logger is not None:
            self._logger.close()
            self._logger = None
        super().closeEvent(event)
