"""RA0L1 advertising payload parsing: bytes in, dataclasses out.

No Qt or bleak imports, so this module is easy to unit-test and is shared by the
BLE scanner, the simulator and the console tools.

Payload versions (value of manufacturer_data[0x0036]; bleak strips the company ID).
Samples are X, Y, Z as int16 little-endian, +/-2 g full scale (16384 counts per g).

  v0  older firmware. Exactly 6 bytes: one sample, no version byte. All 0xFF until
      the first IMU sample.
  v1  current firmware. Exactly 15 bytes, one "block" of two samples:
        [0]      version, 0x01
        [1]      seq, u8: +1 per new block, wraps 255 -> 0
        [2]      motion: bit 0 = moving, bits 1-7 reserved (kept, but ignored here)
        [3..8]   sample 0 (older)
        [9..14]  sample 1 (newer)
      Boot placeholder: seq 0 with all-zero samples. When motion ends, the board
      sends a still block: motion = 0 and one resting sample copied into both slots.
      The byte map in the firmware's src/ble_imu_app.h is the source of truth.

The length tells the two apart, because v0 has no version byte to check. Any other
length or version is an UnknownPacket.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Mapping, Sequence, Union

COMPANY_ID = 0x0036  # Renesas Electronics (other Renesas devices may use it too)
DEVICE_NAME = "RA0L1"

COUNTS_PER_G = 16384.0  # +/-2 g full scale
CLIP_HIGH = 32767
CLIP_LOW = -32768

V0_LEN = 6
V0_PLACEHOLDER = b"\xff" * V0_LEN
_V0_STRUCT = struct.Struct("<hhh")

V1_VERSION = 0x01
V1_RATE_HZ = 50.0  # IMU sample rate: a block's two samples are 1 / V1_RATE_HZ apart
V1_MOVING_BIT = 0x01
_V1_STRUCT = struct.Struct("<BBB6h")  # version, seq, motion, two X/Y/Z samples
V1_LEN = _V1_STRUCT.size  # 15
V1_PLACEHOLDER = bytes([V1_VERSION]).ljust(V1_LEN, b"\x00")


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
    """Accelerometer data.

    v0 carries one sample and nothing else. v1 carries two samples while moving and
    one in a still block, plus the block's sequence number and motion byte.
    """

    version: int
    samples: tuple[AccelSample, ...]  # oldest first
    seq: int | None = None  # v1 only
    rate_hz: float | None = None  # sample rate for multi-sample packets (v1)
    moving: bool | None = None  # v1 only; v0 doesn't say
    motion: int | None = None  # v1 only: the raw motion byte, reserved bits included

    def sample_times(self, t_arrival: float) -> list[float]:
        """Timestamp each sample from the packet's arrival time.

        The newest sample gets the arrival time; older ones are spaced back by
        1 / rate_hz. A single sample (v0, or a v1 still block) gets [t_arrival].

        These are estimates, not true sample times. The PC may first hear a block
        some time after it was filled, and the IMU only takes a sample when it sees
        motion, so the two samples of a block can be further apart than 1 / rate_hz.
        """
        n = len(self.samples)
        if n <= 1 or not self.rate_hz:
            return [t_arrival] * n
        return [t_arrival - (n - 1 - i) / self.rate_hz for i in range(n)]


@dataclass(frozen=True, slots=True)
class NoDataPacket:
    """The board is advertising but has no IMU data yet (boot placeholder)."""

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
    if len(data) == V1_LEN and data[0] == V1_VERSION:
        return _parse_v1(data)
    return UnknownPacket(raw=bytes(data))


def _parse_v1(data: bytes) -> AccelPacket | NoDataPacket:
    _version, seq, motion, *counts = _V1_STRUCT.unpack(data)
    # seq 0 alone doesn't mean "no data": it comes round again after 255. A real
    # sample is never all zero, because gravity always shows on some axis.
    if seq == 0 and not any(counts):
        return NoDataPacket(version=V1_VERSION)

    moving = bool(motion & V1_MOVING_BIT)
    samples = (AccelSample(*counts[:3]), AccelSample(*counts[3:]))
    # Still block: one resting sample copied into both slots, so it's one point.
    # Both conditions matter: later firmware may end a motion with a block that has
    # motion = 0 and two real samples.
    if not moving and samples[0] == samples[1]:
        samples = samples[1:]
    return AccelPacket(version=V1_VERSION, samples=samples, seq=seq, rate_hz=V1_RATE_HZ,
                       moving=moving, motion=motion)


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


def _clamp(v: int) -> int:
    """Limit to int16, as the IMU does when a value goes past full scale."""
    return max(CLIP_LOW, min(CLIP_HIGH, int(v)))


def encode_v0(x: int, y: int, z: int) -> bytes:
    """Build a v0 payload from counts (clamped to int16). Used by the simulator and tests."""
    return _V0_STRUCT.pack(_clamp(x), _clamp(y), _clamp(z))


def encode_v1(
    seq: int, motion: int, older: Sequence[int], newer: Sequence[int] | None = None
) -> bytes:
    """Build a v1 payload from X/Y/Z counts (clamped to int16). Used by the simulator and tests.

    seq wraps like the firmware's uint8_t. Leave out `newer` to copy one sample into
    both slots, as the firmware does for a still block.
    """
    newer = older if newer is None else newer
    return _V1_STRUCT.pack(V1_VERSION, seq % 256, motion, *map(_clamp, older), *map(_clamp, newer))


def seq_delta(prev: int, cur: int) -> int:
    """Blocks advanced between two v1 sequence numbers (u8, wraps 255 -> 0).

    0 = same block heard again, 1 = next block, n > 1 = n - 1 blocks missed.
    It only sees the remainder: 256 blocks (about 10 s of steady motion) also give
    0, so compare the raw bytes to be sure that a block is a repeat.
    """
    return (cur - prev) % 256
