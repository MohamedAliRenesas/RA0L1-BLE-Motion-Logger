"""Console scanner for the RA0L1 BLE motion logger (v0 payload): a quick hardware check
without the GUI.

Prints one line per advert received from the board, then a summary:

    time      RSSI  gap      raw bytes           x         y         z
    3.214 s   -58   201 ms   00 00 00 00 00 40   +0.000 g  +0.000 g  +1.000 g  new

Usage (from the gui_script folder):
    python tools\\scan_console.py                 run until Ctrl+C
    python tools\\scan_console.py --seconds 15    stop after 15 s
    python tools\\scan_console.py --active        active scanning (default is passive)

It decodes v0 on its own, so it doesn't need the ra0l1_viewer package.
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import struct
import time
from dataclasses import dataclass, field

from bleak import BleakScanner
from bleak.exc import BleakError

COMPANY_ID = 0x0036  # Renesas Electronics
DEVICE_NAME = "RA0L1"
V0_LEN = 6  # one sample: 3 x int16 little-endian
COUNTS_PER_G = 16384  # +/-2 g full scale
PLACEHOLDER = b"\xff" * V0_LEN  # sent before the first IMU sample
CLIP_VALUES = (32767, -32768)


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


def format_sample(data: bytes) -> str:
    """Decode a v0 payload into a readable x/y/z string."""
    if data == PLACEHOLDER:
        return "no data yet (all 0xFF)"
    if len(data) != V0_LEN:
        return f"unexpected length {len(data)} (not v0)"
    counts = struct.unpack("<hhh", data)
    parts = []
    for axis, c in zip("xyz", counts):
        clip = " CLIP" if c in CLIP_VALUES else ""
        parts.append(f"{axis} {c / COUNTS_PER_G:+.3f} g{clip}")
    return "  ".join(parts)


async def scan(seconds: float | None, mode: str) -> Stats:
    stats = Stats()
    start = time.perf_counter()

    def on_advert(device, adv) -> None:
        # Runs on the asyncio loop thread (bleak hands WinRT events over to it).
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
            print(f"Found {DEVICE_NAME} at {device.address}\n")
            print(f"{'time':>9}  {'RSSI':>4}  {'gap':>7}  {'raw bytes':<17}  decoded")

        gap = "" if stats.last_time is None else f"{(now - stats.last_time) * 1000:.0f} ms"
        if stats.last_time is not None:
            stats.gaps_ms.append((now - stats.last_time) * 1000)
        stats.last_time = now

        if data == PLACEHOLDER:
            stats.placeholders += 1
        tag = "repeat" if data == stats.last_payload else "new"
        if tag == "new":
            stats.new_payloads += 1
        else:
            stats.repeats += 1
        stats.last_payload = data

        stats.count += 1
        stats.rssi.append(adv.rssi)
        print(
            f"{now - start:7.3f} s  {adv.rssi:>4}  {gap:>7}  {data.hex(' '):<17}  "
            f"{format_sample(data)}  {tag}"
        )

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
          f"{stats.placeholders} placeholder (all 0xFF)")
    if stats.gaps_ms:
        g = stats.gaps_ms
        print(f"gap:       min {min(g):.0f} ms, median {statistics.median(g):.0f} ms, "
              f"max {max(g):.0f} ms")
    print(f"RSSI:      {min(stats.rssi)} to {max(stats.rssi)} dBm")


def main() -> None:
    parser = argparse.ArgumentParser(description="Print decoded RA0L1 BLE adverts (v0).")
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
