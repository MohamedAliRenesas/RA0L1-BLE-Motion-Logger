"""RA0L1 advertising payload parsing: bytes in, dataclasses out.

No Qt or bleak imports, so this module is easy to unit-test and is shared by the
BLE scanner, the simulator and the console tools.

Payload versions (value of manufacturer_data[0x0036]; bleak strips the company ID):

  v0  current firmware. Exactly 6 bytes: one accel sample, 3 x int16 little-endian,
      +/-2 g full scale (16384 counts per g). All 0xFF until the first IMU sample.
  v1  proposal only, not in firmware: [version=0x01][type][seq u8][body...].
      Never 6 bytes long, so length alone tells v0 apart. Not parsed yet: add a
      branch in parse_manufacturer_data() when the firmware exists. The UI only
      sees AccelPacket / NoDataPacket / UnknownPacket and will not need changes.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Mapping, Union

COMPANY_ID = 0x0036  # Renesas Electronics (other Renesas devices may use it too)
DEVICE_NAME = "RA0L1"

COUNTS_PER_G = 16384.0  # +/-2 g full scale
CLIP_HIGH = 32767
CLIP_LOW = -32768

V0_LEN = 6
V0_PLACEHOLDER = b"\xff" * V0_LEN
_V0_STRUCT = struct.Struct("<hhh")


@dataclass(frozen=True, slots=True)
class AccelSample:
    """One accelerometer sample in raw counts."""

    x: int
    y: int
    z: int

    @property
    def g(self) -> tuple[float, float, float]:
        return (self.x / COUNTS_PER_G, self.y / COUNTS_PER_G, self.z / COUNTS_PER_G)

    @property
    def clipped(self) -> tuple[bool, bool, bool]:
        """Per axis: True if the value is pinned at the int16 limit (saturated)."""
        return tuple(v in (CLIP_HIGH, CLIP_LOW) for v in (self.x, self.y, self.z))

    @property
    def any_clipped(self) -> bool:
        return any(self.clipped)


@dataclass(frozen=True, slots=True)
class AccelPacket:
    """Accelerometer data. v0 carries exactly one sample and no sequence number."""

    version: int
    samples: tuple[AccelSample, ...]  # oldest first
    seq: int | None = None  # v1 only
    rate_hz: float | None = None  # sample rate for multi-sample packets (v1)

    def sample_times(self, t_arrival: float) -> list[float]:
        """Timestamp each sample from the packet's arrival time.

        The newest sample gets the arrival time; older ones are spaced back by
        1 / rate_hz. v0 (one sample) just returns [t_arrival].
        """
        n = len(self.samples)
        if n <= 1 or not self.rate_hz:
            return [t_arrival] * n
        return [t_arrival - (n - 1 - i) / self.rate_hz for i in range(n)]


@dataclass(frozen=True, slots=True)
class NoDataPacket:
    """The board is advertising but has not read the IMU yet (v0: all 0xFF)."""

    version: int


@dataclass(frozen=True, slots=True)
class UnknownPacket:
    """Came from the board, but the payload format is not recognised."""

    raw: bytes


Payload = Union[AccelPacket, NoDataPacket, UnknownPacket]


@dataclass(frozen=True, slots=True)
class Advert:
    """One advert received from the board, as delivered to the GUI."""

    t: float  # PC arrival time, time.perf_counter() seconds
    rssi: int | None
    raw: bytes  # manufacturer data value, company ID already stripped
    payload: Payload
    address: str = ""


def is_ra0l1(local_name: str | None, manufacturer_data: Mapping[int, bytes]) -> bool:
    """Match on both name and company ID: other Renesas devices also use 0x0036."""
    return local_name == DEVICE_NAME and COMPANY_ID in manufacturer_data


def parse_manufacturer_data(data: bytes) -> Payload:
    """Decode the manufacturer data value (company ID already stripped)."""
    if len(data) == V0_LEN:
        if data == V0_PLACEHOLDER:
            return NoDataPacket(version=0)
        x, y, z = _V0_STRUCT.unpack(data)
        return AccelPacket(version=0, samples=(AccelSample(x, y, z),))
    # v1 goes here: dispatch on data[0] (version) and data[1] (type).
    return UnknownPacket(raw=bytes(data))


def parse_advert(
    local_name: str | None,
    manufacturer_data: Mapping[int, bytes],
    rssi: int | None,
    t: float,
    address: str = "",
) -> Advert | None:
    """Return an Advert if this advertisement is from the RA0L1 board, else None."""
    if not is_ra0l1(local_name, manufacturer_data):
        return None
    raw = bytes(manufacturer_data[COMPANY_ID])
    return Advert(t=t, rssi=rssi, raw=raw, payload=parse_manufacturer_data(raw), address=address)


def encode_v0(x: int, y: int, z: int) -> bytes:
    """Build a v0 payload from counts (clamped to int16). Used by the simulator and tests."""

    def clamp(v: int) -> int:
        return max(CLIP_LOW, min(CLIP_HIGH, int(v)))

    return _V0_STRUCT.pack(clamp(x), clamp(y), clamp(z))


def seq_delta(prev: int, cur: int) -> int:
    """Packets advanced between two v1 sequence numbers (u8, wraps 255 -> 0).

    0 = same packet heard again, 1 = next packet, n > 1 = n - 1 packets missed.
    """
    return (cur - prev) % 256
