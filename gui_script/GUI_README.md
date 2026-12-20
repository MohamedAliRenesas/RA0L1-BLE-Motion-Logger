# RA0L1 Motion Viewer

A desktop app that shows live accelerometer data from the RA0L1 motion board
(FPB-RA0L1 + ICM-42670-P IMU + DA14531 BLE Pmod).

The RA0L1 only broadcasts BLE advertisements, so it can stay in Software Standby. 
The viewer listens for those advertisements, decodes the X/Y/Z sample in each one and plots it live.

## What you need

- Windows 10 or 11 with Bluetooth turned on (built-in or USB Bluetooth LE adapter)
- The RA0L1 board powered and running its firmware, within a few meters
- For option 2 only: Python 3.11 or newer

There are two ways to run the viewer. Both look and work the same, and both save
recordings to `logs\` in this folder.

## Option 1: the .exe (no Python needed)

Double-click **`release\RA0L1 Motion Viewer.exe`**. It takes a few seconds to open, because it
unpacks itself each time it starts.

The first time on a new PC, Windows may show "Windows protected your PC" because the
.exe isn't signed: click **More info**, then **Run anyway**.

The options in the table below work too, from PowerShell in this folder, for example:

```powershell
& ".\release\RA0L1 Motion Viewer.exe" --sim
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
| `.venv\Scripts\python app.py --log-dir D:\logs` | Save CSV recordings somewhere else |
| `.venv\Scripts\python app.py --help` | List all options |

Close the window (or press Ctrl+C in the console) to stop.

## The window

- **Header:** "Receiving" (green) while advertisements are arriving, "No signal" (red)
  before the first one arrives and after 5 s without one. In the middle, "In motion" while
  the board's values are changing, and "Still (Software Standby)" once the board has
  sent its resting reading and it has stayed the same for 1 s.
- **Readouts:** the latest X, Y, Z and total |a| in g. A yellow **CLIP** badge means the
  value hit the ±2 g limit of the sensor.
- **Plot:** X/Y/Z against time. Yellow rings mark clipped samples. The line breaks
  where no data arrived for more than 5 s.
- **Controls:**
  - **Window:** how many seconds of history to show (5, 10, 30 or 60).
  - **Auto Y range:** zoom the Y axis to the data instead of the fixed ±2 g.
  - **Show |a|:** add the total acceleration trace.
  - **Pause** (or the Space bar): freeze the plot to look at it. While paused you can
    zoom and pan with the mouse. Data and recording carry on in the background.
  - **Record CSV:** save every received advertisement to a new file in `logs\`
    (for example `logs\ra0l1_20261218_123739.csv`). Click again to stop.
- **Status bar:** link state, signal strength (RSSI), packets per second, time since the
  last packet, payload version, and the recording file.

Lying flat, the board should read about (0, 0, +1 g). Shaking it moves all three axes.
When it's held still, no new values arrive and the last one repeats.

## CSV columns

| Column | Meaning |
|---|---|
| `pc_time` | PC clock time, with milliseconds and UTC offset |
| `t_s` | Seconds since the recording started |
| `rssi_dbm` | Signal strength |
| `version` | Payload version (0 for the current firmware) |
| `kind` | `accel`, `no_data` (board has no sample yet) or `unknown` |
| `raw_hex` | The 6 payload bytes as received |
| `x`, `y`, `z` | Raw sensor counts (16384 = 1 g) |
| `x_g`, `y_g`, `z_g` | Acceleration in g |
| `clipped` | Axes at the ±2 g limit, e.g. `z`; empty if none |

## What the board sends

Each advertisement carries the name `RA0L1` and manufacturer data with company ID
`0x0036` (Renesas Electronics) followed by 6 bytes: X, Y, Z as signed 16-bit
little-endian values. ±2 g full scale, so 16384 counts = 1 g. All six bytes are `0xFF`
until the board takes its first sample.

The board advertises every 200 ms, but Windows only picks up some of the
advertisements (about one per second, a little more while the board is moving), so
expect a point or two per second on the plot rather than a smooth curve. The IMU only wakes on motion, so a very slow tilt can
show as "Still".

## Console scanner

A quick hardware check without the GUI. It prints one line per advertisement, then a
summary:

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
(it creates the `release\` folder if it's missing).
The build's working files go to your temp folder, not into this one.

## Folder layout

```
release\
  RA0L1 Motion Viewer.exe   the viewer as one program (option 1)
app.py              start the viewer with Python (option 2)
requirements.txt    Python libraries, with pinned versions
ra0l1_viewer\       the viewer's code
  protocol.py         decodes the advertisement bytes
  models.py           data buffer, link statistics, motion state
  ble_scanner.py      Bluetooth scanning (runs in a background thread)
  simulator.py        fake board for --sim
  csv_logger.py       CSV recording
  ui\                 window, header, plot and theme
tools\
  scan_console.py     console scanner
  build_exe.ps1       rebuilds the .exe
  make_icon.py        draws the .exe's icon (used by build_exe.ps1)
tests\              unit tests
logs\               CSV recordings
```
