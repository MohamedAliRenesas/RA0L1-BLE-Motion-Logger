"""RA0L1 BLE Motion Viewer: entry point.

    python app.py                        scan for the board over BLE (passive)
    python app.py --active               active BLE scanning instead
    python app.py --sim                  fake data, no hardware needed
    python app.py --sim --sim-version 0  fake data from the older v0 firmware
    python app.py --sim --sim-interval-ms 50 --sim-capture 0.2
                                         preview a faster advertising interval
    python app.py --log-dir D:\\logs     where "Record CSV" writes (default: logs\\ here)

The same options work on the packaged program, e.g. "RA0L1 Motion Viewer.exe" --sim
(rebuild it with tools\\build_exe.ps1).
"""

from __future__ import annotations

import argparse
import signal
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from ra0l1_viewer.ui import theme
from ra0l1_viewer.ui.header import chip_icon
from ra0l1_viewer.ui.main_window import MainWindow


def default_log_dir() -> Path:
    """logs\\ next to the .exe when packaged, next to app.py when run from source.

    Both are the same folder when the .exe sits beside app.py. The packaged .exe
    unpacks itself to a temporary folder and runs from there (that's where
    __file__ points), and that folder is deleted on exit, so recordings must not
    go next to __file__. sys.frozen is set only in the .exe.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "logs"
    return Path(__file__).resolve().parent / "logs"


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Live viewer for the RA0L1 BLE motion logger.")
    p.add_argument("--active", action="store_true", help="active BLE scanning (default passive)")
    p.add_argument("--sim", action="store_true", help="use the simulator instead of BLE")
    p.add_argument("--sim-version", type=int, choices=(0, 1), default=1,
                   help="payload version to simulate (default 1, the current firmware)")
    p.add_argument("--sim-interval-ms", type=int, default=200,
                   help="simulated advertising interval in ms (firmware: 200)")
    p.add_argument("--sim-capture", type=float, default=None,
                   help="fraction of simulated adverts the PC hears, 0-1 "
                        "(default as measured on Windows: 0.16 for v1, 0.2 for v0)")
    p.add_argument("--log-dir", type=Path, default=default_log_dir(),
                   help="folder for CSV recordings (default: logs next to app.py or the .exe)")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)

    # Give Qt only the program name so it doesn't try to interpret our options.
    app = QApplication(sys.argv[:1])
    app.setApplicationName("RA0L1 Motion Viewer")
    app.setWindowIcon(chip_icon())  # title bar and taskbar; the .exe file's icon is set at build time
    theme.apply_theme(app)  # before any plot widget is created

    if args.sim:
        from ra0l1_viewer.simulator import Simulator

        source = Simulator(interval_ms=args.sim_interval_ms, capture=args.sim_capture,
                           version=args.sim_version)
        source_name = f"Simulator v{source.version} ({source.interval_ms} ms, {source.capture:.0%} heard)"
    else:
        from ra0l1_viewer.ble_scanner import BleScanner

        mode = "active" if args.active else "passive"
        source = BleScanner(scanning_mode=mode)
        source_name = f"BLE ({mode})"

    window = MainWindow(source, source_name, args.log_dir)
    window.show()
    source.start()

    # Ctrl+C in the console. Python only runs signal handlers when it gets
    # control back from Qt's C++ event loop, so a do-nothing timer hands it
    # control every 200 ms.
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    wake = QTimer()
    wake.timeout.connect(lambda: None)
    wake.start(200)

    rc = app.exec()
    source.stop()  # also called on window close; safe to call twice
    return rc


if __name__ == "__main__":
    sys.exit(main())
