# RA0L1 Motion Viewer

A desktop app that shows live accelerometer data from the RA0L1 motion board
(FPB-RA0L1 + ICM-42670-P IMU + DA14531 BLE Pmod).

The RA0L1 only broadcasts BLE advertisements, so it can stay in Software Standby. 
The viewer listens for those advertisements, decodes the X/Y/Z samples in each one and plots them live.

## What you need

- Windows 10 or 11 with Bluetooth turned on (built-in or USB Bluetooth LE adapter)
- The RA0L1 board powered and running its firmware, within a few meters
- For option 2 only: Python 3.11 or newer

There are two ways to run the viewer. Both look and work the same. The .exe saves
recordings to a `logs\` folder next to itself, the Python version to `logs\` in this
folder.

## Option 1: the .exe (no Python needed)

Download the .exe (about 66 MB) from the [latest release](https://github.com/MohamedAliRenesas/RA0L1-BLE-Motion-Logger/releases/latest)
and double-click it. It takes a few seconds to open, because it unpacks itself each time it
starts.

The first time on a new PC, Windows may show "Windows protected your PC" because the
.exe isn't signed: click **More info**, then **Run anyway**.

The options in the table below work too, from PowerShell in the folder where you saved the
.exe, for example (GitHub replaces the spaces in the file name with dots):

```powershell
& ".\RA0L1.Motion.Viewer.exe" --sim
```

The .exe has no console window, so `--help` shows nothing there.

## Option 2: Python

### Setup (once)

In PowerShell, from this folder:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

This creates a private Python environment in `.venv` (a hidden folder) with the
libraries the viewer uses: bleak (Bluetooth), PySide6 (Qt GUI), pyqtgraph (plots) and numpy.

### Run

```powershell
.venv\Scripts\python app.py
```

Options:

| Command | What it does |
|---|---|
| `.venv\Scripts\python app.py` | Listen for the board (passive scanning) |
| `.venv\Scripts\python app.py --active` | Active scanning instead of passive |
| `.venv\Scripts\python app.py --sim` | Simulated board: no hardware needed |
| `.venv\Scripts\python app.py --sim --sim-version 0` | Simulated board with the older v0 firmware |
| `.venv\Scripts\python app.py --log-dir D:\logs` | Save CSV recordings somewhere else |
| `.venv\Scripts\python app.py --help` | List all options |

Close the window (or press Ctrl+C in the console) to stop.

## The window

- **Header:** "Receiving" (green) while advertisements are arriving, "No signal" (red)
  before the first one arrives and after 5 s without one. In the middle, "In motion" or
  "Still (Software Standby)", as reported by the board. It counts as moving until its LED
  has faded, so "In motion" lasts up to about 2 s after it stops.
- **Readouts:** the latest X, Y, Z and total |a| in g. A yellow **CLIP** badge means the
  value hit the ±2 g limit of the sensor.
- **Plot:** X/Y/Z against time. Each dot is a sample, and yellow rings mark clipped ones.
  While the board is still, dashed lines hold its resting values until it moves again. The
  solid line breaks after a rest, when the board restarts, and where nothing was received
  for more than 5 s.
- **Controls:**
  - **Window:** how many seconds of history to show (5, 10, 30 or 60).
  - **Auto Y range:** zoom the Y axis to the data instead of the fixed ±2 g.
  - **Show |a|:** add the total acceleration trace.
  - **Pause** (or the Space bar): freeze the plot to look at it. While paused you can
    zoom and pan with the mouse. Data and recording carry on in the background.
  - **Record CSV:** save every received advertisement to a new file in the recordings
    folder (for example `logs\ra0l1_20261218_123739.csv`). Click again to stop.
- **Status bar:** link state, signal strength (RSSI), packets per second, time since the
  last packet, payload version, blocks heard, and the recording file. "blocks: 60 heard,
  17%" means the PC heard 60 different blocks, 17% of those the board sent (see
  [What the board sends](#what-the-board-sends)).

Lying flat, the board should read about (0, 0, +1 g). Shaking it moves all three axes.
When it's held still, it sends one resting reading and repeats it, which adds no new
points to the plot.

## CSV columns

Every advertisement heard is logged, repeats included. A block of two samples takes two
rows. To get each sample once, keep only the rows where `new_block` is 1.

| Column | Meaning |
|---|---|
| `pc_time` | PC clock time, with milliseconds and UTC offset |
| `t_s` | Seconds since the recording started. Like `pc_time`, estimated from when the advertisement was heard |
| `rssi_dbm` | Signal strength |
| `version` | Payload version (1 for the current firmware, 0 for older) |
| `kind` | `accel`, `no_data` (board has no sample yet) or `unknown` |
| `raw_hex` | The payload bytes as received (15 for v1, 6 for v0) |
| `x`, `y`, `z` | Raw sensor counts (16384 = 1 g) |
| `x_g`, `y_g`, `z_g` | Acceleration in g |
| `clipped` | Axes at the ±2 g limit, e.g. `z`; empty if none |
| `seq` | The block's sequence number, 0 to 255 (empty for v0) |
| `motion` | The motion byte: 1 = moving, 0 = still (empty for v0) |
| `new_block` | 1 the first time a block appears in the file, 0 when it's heard again (empty for v0) |

## What the board sends

Each advertisement carries the name `RA0L1` and manufacturer data with company ID
`0x0036` (Renesas Electronics), followed by the payload. Samples are X, Y, Z as signed
16-bit little-endian values, ±2 g full scale, so 16384 counts = 1 g.

**Payload v1** (current firmware) is 15 bytes, called a block:

| Byte | Meaning |
|---|---|
| 0 | Version, `0x01` |
| 1 | Sequence number: +1 for every new block, back to 0 after 255 |
| 2 | Motion. Bit 0: 1 = moving, 0 = still. The other bits are reserved |
| 3 to 8 | Older sample |
| 9 to 14 | Newer sample, normally 20 ms later |

- **From power-on until the first movement:** version 1 and 14 zero bytes. The viewer shows
  "receiving (no IMU sample yet)".
- **While moving:** a new block about every 40 ms.
- **After it stops:** the last block repeats while the LED fades. Then the board sends one
  still block, with its resting reading in both sample slots, and repeats it every 200 ms.

**Payload v0** (older firmware) is 6 bytes: one sample, with no sequence number or motion byte. All
six bytes are `0xFF` until the first sample. The viewer still supports it. It plots every
repeat, and works out the motion itself: "In motion" while the values change, "Still" once
they have stayed the same for 1 s.

Windows only picks up some of the advertisements. With v1, expect about four blocks (eight
points) per second while the board is moving, so the plot shows snapshots of a shake rather
than a smooth curve. While it's still, about one advertisement per second arrives.

The IMU only wakes on motion, so a very slow tilt can show as "Still".

## Console scanner

A quick hardware check without the GUI. It prints one line per advertisement, then a
summary with the share of blocks heard and how quickly the still block followed:

```powershell
.venv\Scripts\python tools\scan_console.py --seconds 15
```

## Tests

```powershell
.venv\Scripts\python -m pytest
```

Run this from this folder.

## Rebuilding the .exe

The .exe is a snapshot of the code when it was built. After changing any code, close
the viewer and rebuild it (needs the option 2 setup):

```powershell
powershell -ExecutionPolicy Bypass -File tools\build_exe.ps1
```

It runs the tests, builds for about a minute and replaces `release\RA0L1 Motion Viewer.exe`
(it creates the `release\` folder if it's missing). Git ignores that folder, so a new .exe
has to be attached to a GitHub release to share it.
The build's working files go to your temp folder, not into this one.

## Folder layout

```
release\            created by build_exe.ps1, not in the repository
  RA0L1 Motion Viewer.exe   the .exe you built
app.py              start the viewer with Python (option 2)
requirements.txt    Python libraries, with pinned versions
ra0l1_viewer\       the viewer's code
  protocol.py         decodes the advertisement bytes
  models.py           what goes on the plot, link statistics, motion state
  ble_scanner.py      Bluetooth scanning (runs in a background thread)
  simulator.py        fake board for --sim
  csv_logger.py       CSV recording
  ui\                 window, header, plot and theme
tools\
  scan_console.py     console scanner
  build_exe.ps1       rebuilds the .exe
  make_icon.py        draws the .exe's icon (used by build_exe.ps1)
tests\              unit tests
logs\               CSV recordings from the Python version
```
