"""Console scanner for the RA0L1 BLE motion logger (payloads v0 and v1): a quick
hardware check without the GUI.

Prints one line per advert received from the board, then a summary. A v1 line shows
the block's sequence number, how far it moved on since the previous block (+1 = next
block, +4 = three blocks missed), the motion byte, both samples in g and the raw bytes:

    seq  step  motion      sample 0, older (g)      sample 1, newer (g)
      4    +4  01 moving   +0.085  -0.028  +1.099   -0.166  -0.242  +1.142   new

A * after a value means it is clipped at the +/-2 g limit. "repeat" means the same
bytes as the advert before it, so the raw bytes aren't printed again.

Usage (from the gui_script folder):
    python tools\\scan_console.py                 run until Ctrl+C
    python tools\\scan_console.py --seconds 15    stop after 15 s
    python tools\\scan_console.py --active        active scanning (default is passive)

It decodes the payloads on its own, so it doesn't need the ra0l1_viewer package and
can be used to cross-check it.
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import struct
import time
from dataclasses import dataclass, field
from typing import NamedTuple

from bleak import BleakScanner
from bleak.exc import BleakError

COMPANY_ID = 0x0036  # Renesas Electronics
DEVICE_NAME = "RA0L1"
COUNTS_PER_G = 16384  # +/-2 g full scale
CLIP_VALUES = (32767, -32768)

V0_LEN = 6  # one sample: 3 x int16 little-endian
V0_PLACEHOLDER = b"\xff" * V0_LEN  # sent before the first IMU sample

V1_VERSION = 0x01
V1_STRUCT = struct.Struct("<BBB6h")  # version, seq, motion, two X/Y/Z samples (15 bytes)
V1_MOVING_BIT = 0x01  # bits 1-7 are reserved
V1_BLOCK_S = 0.040  # fastest block rate: two samples at 50 Hz

NO_SIGNAL_S = 5.0  # the viewer's no-signal timeout (models.LinkStats)


class Block(NamedTuple):
    """A decoded v1 payload."""

    seq: int
    motion: int  # raw byte
    samples: tuple[tuple[int, int, int], tuple[int, int, int]]  # counts, oldest first

    @property
    def moving(self) -> bool:
        return bool(self.motion & V1_MOVING_BIT)

    @property
    def is_placeholder(self) -> bool:
        """Sent from boot until the first block. seq 0 alone isn't enough: seq wraps
        to 0. A real sample is never all zero, because gravity shows on some axis."""
        return self.seq == 0 and not any(self.samples[0] + self.samples[1])


class Stop(NamedTuple):
    """The change from moving to still, as heard by the PC."""

    seq: int  # of the still block
    step: int  # blocks since the last moving block heard; 1 = none missed
    since_first_s: float  # since that moving block was first heard
    since_last_s: float  # since it was last heard (its latest repeat)


def decode_v1(data: bytes) -> Block | None:
    """Decode a v1 payload, or return None if it isn't one."""
    if len(data) != V1_STRUCT.size or data[0] != V1_VERSION:
        return None
    _, seq, motion, *c = V1_STRUCT.unpack(data)
    return Block(seq, motion, (tuple(c[:3]), tuple(c[3:])))


def seq_step(last: int, seq: int, silence_s: float) -> int | None:
    """Blocks the board moved on between two different blocks, or None if seq can't tell.

    seq is one byte, so it comes round again every 256 blocks: about 10 s of steady
    motion. silence_s is the time since the previous block was last heard. After a
    longer silence than that, whole turns may have been missed. And if seq moved on
    further than the board could have sent in that time, the board has restarted.
    """
    step = (seq - last) % 256 or 256  # different bytes but the same seq: a full turn
    if silence_s >= 256 * V1_BLOCK_S:
        return None
    if step > 1.25 * silence_s / V1_BLOCK_S + 10:  # margin for clock and arrival jitter
        return None
    return step


@dataclass
class Stats:
    """Counters for the end-of-run summary."""

    count: int = 0
    new_payloads: int = 0
    repeats: int = 0
    placeholders: int = 0
    gaps_ms: list[float] = field(default_factory=list)
    rssi: list[int] = field(default_factory=list)
    last_time: float | None = None
    last_payload: bytes | None = None
    address: str | None = None
    ignored: set[str] = field(default_factory=set)

    # v1 only. The first block heard has no previous one to compare with, so it
    # counts in neither blocks_heard nor blocks_sent.
    last_seq: int | None = None
    blocks_heard: int = 0
    blocks_sent: int = 0  # how far seq moved on over those blocks
    unknown_steps: int = 0  # seq_step() couldn't tell
    # Steps from one moving block to the next one heard, within the same motion. The
    # last step of each motion is left out: its block repeats while the LED fades, so
    # it's often first heard after the motion ended, which would make the rates too low.
    moving_since: float | None = None  # when the latest moving block was first heard
    pending: tuple[int, float] | None = None  # latest (step, seconds), not counted yet
    moving_heard: int = 0
    moving_sent: int = 0
    moving_s: float = 0.0
    stops: list[Stop] = field(default_factory=list)

    def record(self, t: float, rssi: int, data: bytes) -> tuple[bool, int | None]:
        """Count one advert. Returns (new payload?, seq step from the previous block)."""
        silence = 0.0 if self.last_time is None else t - self.last_time
        if self.last_time is not None:
            self.gaps_ms.append(silence * 1000)

        block = decode_v1(data)
        if data == V0_PLACEHOLDER or (block is not None and block.is_placeholder):
            self.placeholders += 1

        # Compare all bytes, not just seq: seq repeats after 256 blocks.
        step = None
        new = data != self.last_payload
        if new:
            self.new_payloads += 1
            step = self._new_block(t, silence, block)
        else:
            self.repeats += 1

        self.count += 1
        self.rssi.append(rssi)
        self.last_time = t
        self.last_payload = data
        return new, step

    def _new_block(self, t: float, silence: float, block: Block | None) -> int | None:
        if block is None:  # v0 or unknown
            self.last_seq = self.moving_since = self.pending = None
            return None
        if block.is_placeholder:  # the board just started: its first block is seq 1
            self.last_seq, self.moving_since, self.pending = 0, None, None
            return None

        step = None
        if self.last_seq is not None:
            step = seq_step(self.last_seq, block.seq, silence)
            if step is None:
                self.unknown_steps += 1
        self.last_seq = block.seq
        if step is None:
            self.moving_since = self.pending = None  # start again from this block
        else:
            self.blocks_heard += 1
            self.blocks_sent += step

        if block.moving:
            if self.pending is not None:  # wasn't the last step after all: count it
                self.moving_heard += 1
                self.moving_sent += self.pending[0]
                self.moving_s += self.pending[1]
            if self.moving_since is not None:
                self.pending = (step, t - self.moving_since)
            self.moving_since = t
        elif self.moving_since is not None:
            self.stops.append(Stop(block.seq, step, t - self.moving_since, silence))
            self.moving_since = self.pending = None
        return step


def format_v0(data: bytes) -> str:
    """Decode a v0 payload into a readable x/y/z string."""
    if data == V0_PLACEHOLDER:
        return "no data yet (all 0xFF)"
    parts = []
    for axis, c in zip("xyz", struct.unpack("<hhh", data)):
        clip = " CLIP" if c in CLIP_VALUES else ""
        parts.append(f"{axis} {c / COUNTS_PER_G:+.3f} g{clip}")
    return "  ".join(parts)


def format_g(counts: tuple[int, int, int]) -> str:
    """One v1 sample in g, always 23 characters wide. * marks a clipped value."""
    return " ".join(f"{c / COUNTS_PER_G:+.3f}" + ("*" if c in CLIP_VALUES else " ") for c in counts)


V0_COLUMNS = f"{'raw bytes':<17}  decoded"
V1_COLUMNS = (f"{'seq':>3}  {'step':>4}  {'motion':<10}  {'sample 0, older (g)':<23}  "
              f"{'sample 1, newer (g)':<23}  {'':<6}  raw bytes")


def format_payload(data: bytes, new: bool, step: int | None) -> tuple[str | None, str]:
    """Return (column headings, text) for the payload part of a line."""
    tag = "new" if new else "repeat"
    block = decode_v1(data)
    if block is not None:
        state = "no data" if block.is_placeholder else "moving" if block.moving else "still"
        step_text = "" if step is None else f"+{step}"
        return V1_COLUMNS, (
            f"{block.seq:>3}  {step_text:>4}  {f'{block.motion:02x} {state}':<10}  "
            f"{format_g(block.samples[0])}  {format_g(block.samples[1])}  {tag:<6}  "
            f"{data.hex(' ') if new else ''}"
        ).rstrip()
    if len(data) == V0_LEN:
        return V0_COLUMNS, f"{data.hex(' '):<17}  {format_v0(data)}  {tag}"
    return None, f"{data.hex(' ')}  unknown payload ({len(data)} bytes)  {tag}"


async def scan(seconds: float | None, mode: str) -> Stats:
    stats = Stats()
    start = time.perf_counter()
    columns: str | None = None  # headings printed last

    def on_advert(device, adv) -> None:
        # Runs on the asyncio loop thread (bleak hands WinRT events over to it).
        nonlocal columns
        data = adv.manufacturer_data.get(COMPANY_ID)
        if data is None:
            return
        if adv.local_name != DEVICE_NAME:
            # Another device using the Renesas company ID: report it once.
            if device.address not in stats.ignored:
                stats.ignored.add(device.address)
                print(f"(ignoring 0x0036 device {device.address}, name {adv.local_name!r})")
            return

        now = time.perf_counter()
        if stats.address is None:
            stats.address = device.address
            print(f"Found {DEVICE_NAME} at {device.address}")
        elif device.address != stats.address and device.address not in stats.ignored:
            stats.ignored.add(device.address)
            print(f"(warning: a second {DEVICE_NAME} at {device.address}; the numbers mix both boards)")

        gap = "" if stats.last_time is None else f"{(now - stats.last_time) * 1000:.0f} ms"
        new, step = stats.record(now, adv.rssi, bytes(data))
        heading, text = format_payload(bytes(data), new, step)
        if heading is not None and heading != columns:  # first advert, or v0 <-> v1
            columns = heading
            print(f"\n{'time':>9}  {'RSSI':>4}  {'gap':>7}  {heading}")
        print(f"{now - start:7.3f} s  {adv.rssi:>4}  {gap:>7}  {text}")

    print(f"Scanning ({mode}) for '{DEVICE_NAME}', company ID 0x{COMPANY_ID:04X}. Ctrl+C to stop.")
    try:
        async with BleakScanner(detection_callback=on_advert, scanning_mode=mode):
            if seconds is None:
                await asyncio.Event().wait()  # wait until Ctrl+C cancels us
            else:
                await asyncio.sleep(seconds)
    finally:
        print_summary(stats, time.perf_counter() - start)
    return stats


def print_summary(stats: Stats, elapsed: float) -> None:
    print("\n--- summary ---")
    if stats.count == 0:
        print(f"No adverts from {DEVICE_NAME} in {elapsed:.1f} s.")
        print("Check: board powered, in range, Bluetooth on in Windows settings.")
        return
    print(f"adverts:   {stats.count} in {elapsed:.1f} s ({stats.count / elapsed:.1f} per s)")
    print(f"payloads:  {stats.new_payloads} new, {stats.repeats} repeats, "
          f"{stats.placeholders} placeholder (no IMU sample yet)")
    if stats.gaps_ms:
        g = stats.gaps_ms
        long_gaps = sum(ms > NO_SIGNAL_S * 1000 for ms in g)
        print(f"gap:       min {min(g):.0f} ms, median {statistics.median(g):.0f} ms, "
              f"max {max(g):.0f} ms; {long_gaps} longer than {NO_SIGNAL_S:.0f} s")
    print(f"RSSI:      {min(stats.rssi)} to {max(stats.rssi)} dBm")
    print_v1_summary(stats)


def print_v1_summary(stats: Stats) -> None:
    """How many blocks were heard, how fast they came, and how motion ended."""
    if stats.blocks_sent:
        print(f"blocks:    {stats.blocks_heard} heard of {stats.blocks_sent} sent "
              f"({stats.blocks_heard / stats.blocks_sent:.0%})")
    if stats.unknown_steps:
        print(f"           {stats.unknown_steps} seq jump(s) not counted: over 10 s of silence, "
              "or the board restarted")
    if stats.moving_s > 0:
        print(f"moving:    {stats.moving_heard / stats.moving_s:.1f} new blocks heard per s, "
              f"{stats.moving_sent / stats.moving_s:.1f} sent per s (over {stats.moving_s:.1f} s)")
    for s in stats.stops:
        missed = f"; {s.step - 1} block(s) between them missed" if s.step > 1 else ""
        print(f"stopped:   still block {s.seq} heard {s.since_first_s:.2f} s after the last moving "
              f"block was first heard, {s.since_last_s:.2f} s after it was last heard{missed}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Print decoded RA0L1 BLE adverts (v0 and v1).")
    parser.add_argument("--seconds", type=float, default=None, help="stop after this many seconds")
    parser.add_argument("--active", action="store_true", help="use active instead of passive scanning")
    args = parser.parse_args()
    mode = "active" if args.active else "passive"
    try:
        asyncio.run(scan(args.seconds, mode))
    except KeyboardInterrupt:
        pass
    except BleakError as e:
        print(f"Bluetooth error: {e}")


if __name__ == "__main__":
    main()
