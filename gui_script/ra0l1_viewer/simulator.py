"""Fake RA0L1 packet source with the same signals as ble_scanner.BleScanner.

It imitates the firmware and what Windows actually hears. For both payload versions:
  - the first second carries the boot placeholder (no IMU sample yet);
  - motion lasts 8 s, then the board rests;
  - Z swings past +2 g so some samples clip at +32767;
  - the PC only hears a fraction of adverts (capture), as measured on Windows with
    the real board: about 0.2 for v0 and 0.16 for v1;
  - every 30 s the PC hears nothing for 7 s (board out of range), which
    exercises the "no signal" state (after 5 s) and the line break at gaps.

v1 (default), current firmware:
  - while moving, the IMU is sampled every 20 ms, and every second sample completes a
    block. Each new block restarts advertising, so it's sent at once: every 40 ms;
  - when motion ends, the last moving block repeats every interval_ms while the LED
    fades (2 s). Then the still block is sent, and repeats for the rest of the 6 s.

v0, older firmware:
  - the board advertises every interval_ms (firmware: 200 ms), with a new sample each
    time while moving;
  - it rests for 4 s, during which the last payload repeats.

Packets go through protocol.encode_v0 / encode_v1 and parse_advert, so the GUI gets
exactly what the real scanner would send. Try --sim-interval-ms 50 to preview a faster
advertising interval (v1: only affects repeats), or --sim-capture 1.0 to see every
advert.
"""

from __future__ import annotations

import math
import random
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from ra0l1_viewer.protocol import (
    COMPANY_ID,
    COUNTS_PER_G,
    DEVICE_NAME,
    V0_PLACEHOLDER,
    V1_MOVING_BIT,
    V1_PLACEHOLDER,
    V1_RATE_HZ,
    encode_v0,
    encode_v1,
    parse_advert,
)

MOVE_S = 8.0
STILL_S = {0: 4.0, 1: 6.0}  # by payload version; v1 includes the LED fade
FADE_S = 2.0  # v1: LED fade between the last sample and the still block
PLACEHOLDER_S = 1.0
DROPOUT_EVERY_S = 30.0
DROPOUT_S = 7.0  # longer than the 5 s no-signal timeout in models.LinkStats
CAPTURE = {0: 0.2, 1: 0.16}  # fraction of adverts Windows hears, by payload version


class Simulator(QObject):
    advert_received = Signal(object)  # protocol.Advert
    status_changed = Signal(str, str)  # (state, detail)

    def __init__(self, interval_ms: int = 200, capture: float | None = None, version: int = 1,
                 parent: QObject | None = None):
        super().__init__(parent)
        if version not in CAPTURE:
            raise ValueError(f"unknown payload version {version}")
        self.version = version
        self.interval_ms = interval_ms
        self.capture = CAPTURE[version] if capture is None else capture
        self._rng = random.Random()
        self._reset()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        # v0 ticks once per advert, v1 once per IMU sample.
        self._timer.setInterval(interval_ms if version == 0 else round(1000 / V1_RATE_HZ))
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._reset()
        self._t0 = time.perf_counter()
        self._timer.start()
        self.status_changed.emit("scanning", "simulator")

    def stop(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self.status_changed.emit("stopped", "")

    def _reset(self) -> None:
        """Power-on state."""
        self._t0 = 0.0
        self._payload = V0_PLACEHOLDER if self.version == 0 else V1_PLACEHOLDER
        # v1 only
        self._seq = 1  # of the next block
        self._samples: list[tuple[int, int, int]] = []  # the block being filled
        self._last_sample_t: float | None = None  # None while resting
        self._next_advert_t = 0.0  # when the current payload is due to repeat

    def _tick(self) -> None:
        now = time.perf_counter()
        t = now - self._t0

        moving = t >= PLACEHOLDER_S and (t % (MOVE_S + STILL_S[self.version])) < MOVE_S
        advertised = self._board_v0(t, moving) if self.version == 0 else self._board_v1(t, moving)
        if not advertised:
            return

        # "Out of range": nothing heard for DROPOUT_S at the end of each cycle.
        if (t % DROPOUT_EVERY_S) >= DROPOUT_EVERY_S - DROPOUT_S:
            return

        # "Windows": hears only some adverts.
        if self._rng.random() < self.capture:
            rssi = -50 + int(self._rng.gauss(0, 3))
            adv = parse_advert(DEVICE_NAME, {COMPANY_ID: self._payload}, rssi, now, "SIMULATOR")
            self.advert_received.emit(adv)

    # --- "firmware": update the payload, return True if an advert goes out now ----

    def _board_v0(self, t: float, moving: bool) -> bool:
        if moving:  # new sample; while still, the payload stays the same
            self._payload = encode_v0(*self._motion_counts(t))
        return True

    def _board_v1(self, t: float, moving: bool) -> bool:
        if moving:
            self._last_sample_t = t
            self._samples.append(self._motion_counts(t))
            if len(self._samples) == 2:
                self._new_block(t, V1_MOVING_BIT, *self._samples)
                return True
        elif self._last_sample_t is not None and t - self._last_sample_t >= FADE_S:
            self._last_sample_t = None
            self._new_block(t, 0, self._rest_counts())  # one sample fills both slots
            return True

        if t < self._next_advert_t:
            return False
        # Step from the due time, not from t, so timer jitter doesn't add up.
        self._next_advert_t = max(self._next_advert_t + self.interval_ms / 1000, t)
        return True

    def _new_block(self, t: float, motion: int, *samples: tuple[int, int, int]) -> None:
        """Swap in a new payload and restart advertising, which sends it at once."""
        self._payload = encode_v1(self._seq, motion, *samples)
        self._seq = (self._seq + 1) % 256
        self._samples.clear()  # also drops a half-filled block when motion ends
        self._next_advert_t = t + self.interval_ms / 1000

    # --- fake IMU -------------------------------------------------------------

    def _motion_counts(self, t: float) -> tuple[int, int, int]:
        n = lambda: self._rng.gauss(0, 0.02)  # ~20 mg noise
        gx = 0.7 * math.sin(2 * math.pi * 1.1 * t) + n()
        gy = 0.35 * math.sin(2 * math.pi * 0.6 * t + 1.0) + n()
        gz = 1.0 + 1.15 * math.sin(2 * math.pi * 0.9 * t) + n()  # peaks above +2 g -> clips
        return tuple(round(g * COUNTS_PER_G) for g in (gx, gy, gz))

    def _rest_counts(self) -> tuple[int, int, int]:
        """Lying flat, a little different each time, as on the real board."""
        return tuple(round((g + self._rng.gauss(0, 0.005)) * COUNTS_PER_G) for g in (0.02, -0.02, 1.01))
