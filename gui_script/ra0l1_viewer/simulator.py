"""Fake RA0L1 packet source with the same signals as ble_scanner.BleScanner.

It imitates the v0 firmware and what Windows actually hears:
  - the board advertises every interval_ms (firmware: 200 ms);
  - the first second carries the all-0xFF placeholder (no IMU sample yet);
  - it alternates 8 s of motion with 4 s of stillness; while still, the last
    payload repeats, as on the real board;
  - Z swings past +2 g so some samples clip at +32767;
  - the PC only hears a fraction of adverts (capture). About 0.2 matches the
    ~1 packet/s measured on Windows with the board at a 200 ms interval;
  - every 30 s the PC hears nothing for 7 s (board out of range), which
    exercises the "no signal" state (after 5 s) and the line break at gaps.

Packets go through protocol.encode_v0 / parse_advert, so the GUI gets exactly
what the real scanner would send. Try --sim-interval-ms 50 to preview a faster
advertising interval, or --sim-capture 1.0 to see every advert.
"""

from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from ra0l1_viewer.protocol import COMPANY_ID, COUNTS_PER_G, DEVICE_NAME, V0_PLACEHOLDER, encode_v0, parse_advert

MOVE_S = 8.0
STILL_S = 4.0
PLACEHOLDER_S = 1.0
DROPOUT_EVERY_S = 30.0
DROPOUT_S = 7.0  # longer than the 5 s no-signal timeout in models.LinkStats


class Simulator(QObject):
    advert_received = Signal(object)  # protocol.Advert
    status_changed = Signal(str, str)  # (state, detail)

    def __init__(self, interval_ms: int = 200, capture: float = 0.2, parent: QObject | None = None):
        super().__init__(parent)
        self.interval_ms = interval_ms
        self.capture = capture
        self._rng = random.Random()
        self._payload = V0_PLACEHOLDER
        self._t0 = 0.0
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(interval_ms)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._t0 = time.perf_counter()
        self._payload = V0_PLACEHOLDER
        self._timer.start()
        self.status_changed.emit("scanning", "simulator")

    def stop(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self.status_changed.emit("stopped", "")

    def _tick(self) -> None:
        now = time.perf_counter()
        t = now - self._t0

        # "Firmware": new sample while moving; while still, payload stays the same.
        if t >= PLACEHOLDER_S and (t % (MOVE_S + STILL_S)) < MOVE_S:
            self._payload = encode_v0(*self._motion_counts(t))

        # "Out of range": nothing heard for DROPOUT_S at the end of each cycle.
        if (t % DROPOUT_EVERY_S) >= DROPOUT_EVERY_S - DROPOUT_S:
            return

        # "Windows": hears only some adverts.
        if self._rng.random() < self.capture:
            rssi = -50 + int(self._rng.gauss(0, 3))
            adv = parse_advert(DEVICE_NAME, {COMPANY_ID: self._payload}, rssi, now, "SIMULATOR")
            self.advert_received.emit(adv)

    def _motion_counts(self, t: float) -> tuple[int, int, int]:
        n = lambda: self._rng.gauss(0, 0.02)  # ~20 mg noise
        gx = 0.7 * math.sin(2 * math.pi * 1.1 * t) + n()
        gy = 0.35 * math.sin(2 * math.pi * 0.6 * t + 1.0) + n()
        gz = 1.0 + 1.15 * math.sin(2 * math.pi * 0.9 * t) + n()  # peaks above +2 g -> clips
        return tuple(round(g * COUNTS_PER_G) for g in (gx, gy, gz))
