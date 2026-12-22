"""CSV logging of received adverts. No Qt imports, so it is unit-tested directly.

One row per accel sample (v0 and v1 still blocks: one per advert, v1 moving blocks:
two), or one row with empty decoded columns for adverts without samples (placeholder
or unknown payload). Every advert is logged, repeats included, so the file is a
faithful record of what the PC heard. Keep only the rows with new_block = 1 to get
each v1 sample once.

Columns:
  pc_time   PC wall clock, ISO 8601 with milliseconds and UTC offset
  t_s       seconds since recording started (high resolution). Both times are estimated
            from when the advert was heard, so a repeat gets the time of the repeat
  rssi_dbm  signal strength reported by Windows
  version   payload version (1 = current firmware, 0 = older), empty if unknown
  kind      accel | no_data | unknown
  raw_hex   manufacturer data value as received (company ID stripped)
  x, y, z   raw counts (int16)
  x_g ...   acceleration in g
  clipped   axes pinned at the int16 limit, e.g. "z" or "xz"; empty if none
  seq       v1: the block's sequence number, 0-255
  motion    v1: the motion byte as received, in decimal (bit 0: 1 = moving, 0 = still)
  new_block v1: 1 the first time a block is logged in this file, 0 when it is heard again

The last three are empty for v0, which has no seq or motion byte and can't tell a repeat
from an identical new sample.
"""

from __future__ import annotations

import csv
import time
from datetime import datetime
from pathlib import Path

from ra0l1_viewer.protocol import AccelPacket, Advert, NoDataPacket

HEADER = ["pc_time", "t_s", "rssi_dbm", "version", "kind", "raw_hex",
          "x", "y", "z", "x_g", "y_g", "z_g", "clipped",
          "seq", "motion", "new_block"]


def new_log_path(folder: Path, now: datetime | None = None) -> Path:
    """A path like folder/ra0l1_20261218_143005.csv that does not exist yet."""
    stamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S")
    path = folder / f"ra0l1_{stamp}.csv"
    n = 2
    while path.exists():
        path = folder / f"ra0l1_{stamp}_{n}.csv"
        n += 1
    return path


class CsvLogger:
    """Writes adverts to a new CSV file. Raises OSError if it cannot be created."""

    def __init__(self, path: Path, t0: float | None = None):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        # Advert times come from time.perf_counter() (precise, but not a date).
        # Convert to wall-clock time with a fixed offset taken now.
        self._t0 = time.perf_counter() if t0 is None else t0
        self._wall_offset = time.time() - time.perf_counter()
        # "x": never overwrite an existing file. buffering=1: flush every line,
        # so the file is complete up to the last packet even if the app crashes.
        self._file = open(path, "x", newline="", encoding="utf-8", buffering=1)
        self._writer = csv.writer(self._file)
        self._writer.writerow(HEADER)
        self.rows = 0
        # Tracked per file, so a recording that starts while the board is still marks
        # the first resting row as new, even if the plot already has that block.
        self._last_raw: bytes | None = None

    def write(self, adv: Advert) -> None:
        payload = adv.payload
        rssi = "" if adv.rssi is None else adv.rssi
        raw_hex = adv.raw.hex(" ")
        if isinstance(payload, AccelPacket):
            block = ["", "", ""]
            if payload.seq is not None:  # v1
                # Compare all the bytes: seq alone repeats after 256 blocks.
                block = [payload.seq, payload.motion, int(adv.raw != self._last_raw)]
            self._last_raw = adv.raw
            for t, s in zip(payload.sample_times(adv.t), payload.samples):
                clipped = "".join(a for a, c in zip("xyz", s.clipped) if c)
                gx, gy, gz = s.g
                self._writer.writerow([
                    self._wall(t), f"{t - self._t0:.3f}", rssi, payload.version, "accel", raw_hex,
                    s.x, s.y, s.z, f"{gx:.5f}", f"{gy:.5f}", f"{gz:.5f}", clipped,
                    *block,
                ])
                self.rows += 1
        else:
            version, kind = "", "unknown"
            if isinstance(payload, NoDataPacket):
                version, kind = payload.version, "no_data"
                self._last_raw = adv.raw  # the board restarted
            self._writer.writerow([
                self._wall(adv.t), f"{adv.t - self._t0:.3f}", rssi, version, kind, raw_hex,
                *[""] * (len(HEADER) - 6),
            ])
            self.rows += 1

    def close(self) -> None:
        if not self._file.closed:
            self._file.close()

    def __enter__(self) -> CsvLogger:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _wall(self, t: float) -> str:
        ts = t + self._wall_offset
        return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="milliseconds")
