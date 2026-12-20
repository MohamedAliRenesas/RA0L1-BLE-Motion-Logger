"""Data models for the GUI: accel ring buffer, link statistics, motion state.

No Qt imports, so these are unit-tested directly.
"""

from __future__ import annotations

from collections import deque
from typing import NamedTuple

import numpy as np

from ra0l1_viewer.protocol import AccelPacket, Advert, NoDataPacket

NO_CLIP = (False, False, False)


class Point(NamedTuple):
    """One accel point: time (s), x/y/z (g) and per-axis clipped flags."""

    t: float
    x: float
    y: float
    z: float
    clipped: tuple[bool, bool, bool]


class BufferView(NamedTuple):
    """Copies of buffer contents in time order."""

    t: np.ndarray  # (n,) seconds
    xyz: np.ndarray  # (n, 3) g
    clipped: np.ndarray  # (n, 3) bool, per axis
    gap_before: np.ndarray  # (n,) bool: don't draw a line from the previous point


class AccelBuffer:
    """Fixed-capacity ring buffer of accel points.

    Points must be appended in time order (arrival time is monotonic). When full,
    the oldest point is overwritten. Capacity 4096 holds 60 s even at 50 Hz.
    """

    def __init__(self, capacity: int = 4096):
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.capacity = capacity
        self._t = np.zeros(capacity)
        self._xyz = np.zeros((capacity, 3))
        self._clip = np.zeros((capacity, 3), dtype=bool)
        self._gap = np.zeros(capacity, dtype=bool)
        self._next = 0  # index the next point is written to
        self._count = 0

    def __len__(self) -> int:
        return self._count

    def clear(self) -> None:
        self._next = 0
        self._count = 0

    def append(
        self,
        t: float,
        x: float,
        y: float,
        z: float,
        clipped: tuple[bool, bool, bool] = NO_CLIP,
        gap_before: bool = False,
    ) -> None:
        i = self._next
        self._t[i] = t
        self._xyz[i] = (x, y, z)
        self._clip[i] = clipped
        self._gap[i] = gap_before
        self._next = (i + 1) % self.capacity
        self._count = min(self._count + 1, self.capacity)

    def latest(self) -> Point | None:
        """The newest point, or None if empty."""
        if self._count == 0:
            return None
        i = (self._next - 1) % self.capacity
        x, y, z = map(float, self._xyz[i])
        return Point(float(self._t[i]), x, y, z, tuple(bool(c) for c in self._clip[i]))

    def view(self, t_min: float | None = None) -> BufferView:
        """Return copies of the contents in time order, optionally only t >= t_min."""
        if self._count < self.capacity:
            n = self._count
            v = BufferView(self._t[:n].copy(), self._xyz[:n].copy(),
                           self._clip[:n].copy(), self._gap[:n].copy())
        else:
            # Full: the oldest point is at _next. np.roll returns new arrays.
            s = -self._next
            v = BufferView(np.roll(self._t, s), np.roll(self._xyz, s, axis=0),
                           np.roll(self._clip, s, axis=0), np.roll(self._gap, s))
        if t_min is not None:
            start = int(np.searchsorted(v.t, t_min, side="left"))
            v = BufferView(*(a[start:] for a in v))
        return v


def connect_mask(gap_before: np.ndarray) -> np.ndarray:
    """pyqtgraph `connect` array: element i joins point i to point i+1.

    A point flagged gap_before is not joined to the one before it. The last
    element has no next point and is ignored by pyqtgraph.
    """
    connect = np.ones(len(gap_before), dtype=np.int32)
    if len(gap_before) > 1:
        connect[:-1] = ~gap_before[1:]
    return connect


class LinkStats:
    """Tracks what the status bar shows: state, packet rate, age, RSSI, version."""

    SCANNING = "scanning"
    RECEIVING = "receiving"
    NO_SIGNAL = "no signal"

    def __init__(self, rate_window: float = 5.0, timeout: float = 5.0):
        # A 5 s window keeps the rate readable at ~1-2 packets/s (Windows catches
        # only a fraction of adverts); a 1 s window would jump between 0, 1 and 2.
        # timeout is 5 s, not 3: Windows hears only ~1 in 5-7 adverts, and with
        # the board sitting still we saw silences of 3.2 and 3.7 s, which would
        # have shown "no signal" and broken the plot line for no real reason.
        self.rate_window = rate_window
        self.timeout = timeout
        self._times: deque[float] = deque()
        self.last_time: float | None = None
        self.last_rssi: int | None = None
        self.last_version: int | None = None
        self.total = 0

    def reset(self) -> None:
        self.__init__(self.rate_window, self.timeout)

    def record(self, t: float, rssi: int | None, version: int | None) -> None:
        self._times.append(t)
        self.last_time = t
        self.last_rssi = rssi
        if version is not None:
            self.last_version = version
        self.total += 1

    def rate(self, now: float) -> float:
        """Packets per second over the last rate_window seconds."""
        cutoff = now - self.rate_window
        while self._times and self._times[0] < cutoff:
            self._times.popleft()
        return len(self._times) / self.rate_window

    def age(self, now: float) -> float | None:
        """Seconds since the last packet, or None if none yet."""
        return None if self.last_time is None else max(0.0, now - self.last_time)

    def state(self, now: float) -> str:
        age = self.age(now)
        if age is None:
            return self.SCANNING
        return self.RECEIVING if age <= self.timeout else self.NO_SIGNAL


class MotionTracker:
    """Infers whether the board is moving from the v0 payload stream.

    The firmware only updates the payload when the IMU's wake-on-motion
    interrupt fires, so a repeating payload means no new samples: the board is
    still and the RA0L1 is in Software Standby (the DA14531 keeps advertising on
    its own). When the LED fade ends (up to ~2 s after the last motion), the
    firmware reads the IMU once more and advertises that resting orientation,
    then the MCU enters Software Standby. So the last payload change of a motion
    episode marks the move into standby, and STILL is reported once that payload
    has been unchanged for still_after_s AND a repeat has actually been heard.
    Missed adverts alone never count as stillness.

    1 s, not 2: Windows hears an advert only every ~1 s, so with 2 s a short
    rest often had no qualifying repeat and stayed "moving" throughout (seen on
    hardware: a 6 s rest never showed still). Possible side effect: a repeat
    heard during the LED fade shows STILL briefly, then the resting advert flips
    it to MOVING for one advert before STILL again.

    Limits: a slow tilt (< 50 mg change between 20 ms samples) never wakes the
    IMU, so it reads as still, exactly as the firmware sees it. For v1: if the
    firmware sends new samples while still, a payload change no longer means
    motion and this needs a variance check instead.
    """

    UNKNOWN = "unknown"
    MOVING = "moving"
    STILL = "still"

    def __init__(self, still_after_s: float = 1.0):
        self.still_after_s = still_after_s
        self.state = self.UNKNOWN
        self._last_raw: bytes | None = None
        self._last_change_t: float | None = None  # first arrival of the current payload

    def update(self, adv: Advert) -> None:
        payload = adv.payload
        if isinstance(payload, NoDataPacket):
            # No IMU sample since boot: the board hasn't moved since it started.
            self.state = self.STILL
            self._last_raw, self._last_change_t = adv.raw, None
            return
        if not isinstance(payload, AccelPacket):
            return  # unknown format: no information
        if self._last_raw is None:
            self._last_raw = adv.raw  # first sample: nothing to compare yet
            return
        if adv.raw != self._last_raw:
            self._last_raw, self._last_change_t = adv.raw, adv.t
            self.state = self.MOVING
        elif self._last_change_t is None or adv.t - self._last_change_t >= self.still_after_s:
            self.state = self.STILL
