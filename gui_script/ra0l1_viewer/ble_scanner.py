"""BLE advertisement scanner: bleak on a worker thread, results as Qt signals.

Why a worker thread (and not qasync):
  On Windows, bleak's WinRT backend only gets callbacks on a COM "MTA" thread.
  Qt initialises the main (GUI) thread as "STA", so bleak cannot run there
  without extra workarounds. A plain Python thread starts with COM uninitialised,
  WinRT makes it MTA, and bleak works normally inside asyncio.run().

How results reach the GUI:
  The worker thread calls advert_received.emit(advert). The receiving slot
  belongs to a widget that lives in the GUI thread, so Qt sees the thread
  mismatch and queues the call (a "queued connection"): the slot runs later on
  the GUI thread, from its event loop. No locks are needed in the GUI code.
  Connect these signals to methods of QObjects (not plain lambdas) so Qt
  knows which thread the receiver lives in.
"""

from __future__ import annotations

import asyncio
import threading
import time

from bleak import BleakScanner
from bleak.exc import BleakError
from PySide6.QtCore import QObject, Signal

from ra0l1_viewer.protocol import parse_advert

RETRY_DELAY_S = 5.0  # wait before retrying after an error (e.g. Bluetooth off)


class BleScanner(QObject):
    """Scans for RA0L1 adverts and emits them. Same signals as simulator.Simulator."""

    advert_received = Signal(object)  # protocol.Advert
    status_changed = Signal(str, str)  # (state, detail); state: scanning | stopped | error

    def __init__(self, scanning_mode: str = "passive", parent: QObject | None = None):
        super().__init__(parent)
        self._mode = scanning_mode
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    # --- called from the GUI thread -------------------------------------------

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._thread_main, name="ble-scanner", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 3.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)
            self._thread = None

    # --- runs on the worker thread --------------------------------------------

    def _thread_main(self) -> None:
        while not self._stop.is_set():
            try:
                asyncio.run(self._scan())
            except BleakError as e:
                self.status_changed.emit("error", str(e))
            except Exception as e:  # keep the thread alive; show the problem
                self.status_changed.emit("error", f"{type(e).__name__}: {e}")
            else:
                break  # _scan returned because stop() was called
            self._stop.wait(RETRY_DELAY_S)
        self.status_changed.emit("stopped", "")

    async def _scan(self) -> None:
        async with BleakScanner(detection_callback=self._on_advert, scanning_mode=self._mode):
            self.status_changed.emit("scanning", self._mode)
            # Check for stop() ten times a second. Simpler than waking the
            # asyncio loop from another thread, and costs nothing noticeable.
            while not self._stop.is_set():
                await asyncio.sleep(0.1)

    def _on_advert(self, device, adv) -> None:
        # Called by bleak on this thread's asyncio loop. Keep it fast: filter,
        # parse, emit. No UI work here.
        parsed = parse_advert(
            adv.local_name, adv.manufacturer_data, adv.rssi, time.perf_counter(), device.address
        )
        if parsed is not None:
            self.advert_received.emit(parsed)
