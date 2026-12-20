# RA0L1 BLE Motion Logger

This FreeRTOS application turns the FPB-RA0L1 into a low-power motion beacon. An ICM-42670-P accelerometer wakes the RA0L1 when it detects motion, the IMU Thread reads the new X/Y/Z sample over I2C, and a DA14531 Bluetooth LE module broadcasts it in non-connectable advertisements through FSP's GTL driver. LED2 brightens with the amount of motion and fades out once the board is still, after which the RA0L1 returns to Software Standby while the DA14531 keeps advertising on its own. The project uses FSP 6.6.0 and fits within the RA0L1's 16 KB SRAM. A desktop viewer in [`gui_script`](gui_script) plots the broadcast data live.

## Application structure

### IMU Thread

[`imu_thread_entry.c`](src/imu_thread_entry.c) uses a 1,024-byte stack. At startup, it opens the IICA bus through `imu_init()` and configures the ICM-42670-P (I2C address `0x68`):

- **Data format:** little-endian sensor data (`INTF_CONFIG0`), so each 6-byte read lands directly in an `int16_t` X/Y/Z buffer.
- **Interrupt pin:** INT1 as a pulsed, push-pull, active-high output.
- **Accelerometer:** ±2 g full scale at 50 Hz (`ACCEL_CONFIG0`), running in low-power mode.
- **Wake-on-motion (WOM):** a threshold of about 50 mg on each axis (13 × 3.9 mg), comparing each sample with the previous one, routed to INT1. The thresholds are MREG1 registers, so they are written while the accelerometer is briefly in low-noise mode.

The thread then opens the low-power driver (`g_lpm0`, Software Standby), enables IRQ6 on **P409** for INT1, and starts the TAU PWM that drives LED2: TAU channel 0 sets a 1 kHz period from the 32 MHz CK00 clock (32,000 counts), and channel 2 outputs the duty cycle on **TO02 / P104**.

Each WOM interrupt runs `motion_irq()`, which wakes the thread with a task notification. The thread reads the sample starting at `ACCEL_DATA_X1`, measures the motion as |ΔX| + |ΔY| + |ΔZ| against the previous sample, and adds 1/16 of it (`TAU_PWM_STEP`) to the LED2 duty cycle, capped at 100% (`TAU_MAX_COUNT`). The first sample after the LED goes dark only seeds the comparison. Every sample overwrites `g_imu_buf`, and every fifth one (`IMU_ADV_INT`) sets `BLE_IMU_EVENT` to request an advertising update.

While LED2 is lit, the thread waits at most 20 ms for the next interrupt. Each timeout fades the duty cycle by 1/12 of its value (`TAU_PWM_DECREMENT`), with a minimum step of 1 count, so LED2 goes from full brightness to off in about 2 seconds. When it reaches 0, the thread reads the IMU once more and sends that resting orientation to the BLE Thread, then waits indefinitely for the next motion interrupt.

[`imu.c`](src/imu.c) implements register reads and writes over IICA channel 1 (standard mode) with a 50 ms timeout (`IMU_IIC_TO`), plus the indirect MREG1 write sequence. Register addresses, settings, and tuning constants are defined in [`imu.h`](src/imu.h).

### BLE Thread

[`ble_thread_entry.c`](src/ble_thread_entry.c) uses a 1,024-byte stack. It creates the event group used by the GTL driver, then calls `RM_BLE_ABS_Open()`, which resets the DA14531 and loads its firmware image from RA0L1 flash over SAU UART0 at **115200 baud**. The thread runs `R_BLE_Execute()` until `gap_cb()` reports `BLE_GAP_EVENT_STACK_ON`.

Advertising uses these settings:

| Setting | Value |
|---|---|
| Type | Legacy, non-connectable and non-scannable (`BLE_GAP_LEGACY_PROP_ADV_NONCONN_IND`) |
| Interval | 200 ms (`BLE_GAP_INTERVAL_UNITS` = 320 × 0.625 ms) |
| Channels | All three advertising channels |
| Data | Local name and manufacturer data (see below) |

The board never accepts a connection, so no GATT services are used. The GATT callback tables are empty, and [`qe_ble_profile.c`](src/qe_ble_profile.c) holds only the minimal database stubs that the driver requires.

In its main loop, the thread runs `R_BLE_Execute()` until the driver has no queued work, clears `g_ble_busy`, and waits on the event group for either GTL driver work (`BLE_EVENT_PATTERN`) or `BLE_IMU_EVENT`. On an IMU event, it stops advertising, copies the latest sample from `g_imu_buf` into the payload, reloads the advertising data, and restarts advertising. `R_BLE_GAP_StopAdv()` waits for the DA14531's confirmation, so this exchange runs entirely within the BLE Thread.

### Advertising payload

The 17-byte advertising payload is defined in [`ble_imu_app.h`](src/ble_imu_app.h) and `ble_thread_entry.c`. The DA14531 adds the Flags structure itself.

| Bytes | Content |
|---|---|
| `06 09 52 41 30 4C 31` | Complete Local Name: `RA0L1` |
| `09 FF 36 00` | Manufacturer Specific Data, company ID `0x0036` (Renesas Electronics Corporation) |
| `XL XH YL YH ZL ZH` | Latest X/Y/Z sample, signed 16-bit little-endian |

At ±2 g, 16,384 counts equal 1 g, so a board lying flat reads about (0, 0, +16384), sent as `… 00 40` for Z. All six sample bytes are `0xFF` until the first motion sample is taken.

### Low-power operation

`vApplicationIdleHook()` in `imu_thread_entry.c` disables interrupts, suspends the scheduler, and enters Software Standby only when neither `g_ble_busy` nor `g_imu_busy` is set. Software Standby stops the SAU UART, SysTick, and TAU, so each flag protects an operation that needs them:

- **`g_ble_busy`:** set until the BLE Thread is idle and waiting for events, so a GTL exchange with the DA14531 is never cut off.
- **`g_imu_busy`:** set until IRQ6 is enabled, and afterwards whenever LED2 is lit, so the fade timing and PWM keep running.

IRQ6 (the IMU's INT1) is the only Software Standby wake source. While the RA0L1 sleeps, the DA14531 keeps advertising the last payload on its own, so a still board continues to broadcast its resting orientation.

### Shared components and SRAM

| Object | Capacity | Role |
|---|---|---|
| `g_imu_buf` | 1 × 6-byte item | Latest X/Y/Z sample, IMU Thread to BLE Thread (overwritten) |
| `g_ble_event_group_handle` | Event group | GTL driver work bits (`0x0A0A`) and the IMU update bit (`0x1001`) |
| `g_imu_busy`, `g_ble_busy` | Flags | Block Software Standby while either thread needs its peripherals |

Both application threads have 1,024-byte stacks and priority 1. FreeRTOS uses heap_4 with a 2,048-byte heap, and the GTL driver reserves a 4,224-byte message pool. The reference Debug build's RAM sections total 15,428 bytes, about 94% of SRAM, and its code flash use is about 48.3 KB of 64 KB, including the 15,388-byte DA14531 firmware image. These figures describe the linked layout, not measured runtime stack or heap usage.

## Project setup and configuration

This project is a Renesas RA CMake project generated by the RA Smart Configurator (RASC). The FSP configuration is stored in `configuration.xml`; RASC generates `ra/`, `ra_gen/`, and `ra_cfg/` from it.

### Requirements and hardware

Use an FPB-RA0L1, a US159-DA14531EVZ Rev C Bluetooth LE Pmod, a QCIOT-ICM42670POCZ (ICM-42670-P) Pmod, a data-capable USB-C cable, and a PC with Bluetooth LE to run the viewer. Building requires FSP/RASC 6.6.0, the Arm LLVM toolchain, CMake, and the build tool selected by your kit or preset, such as Ninja. For VS Code, install the Renesas development/debug extensions and CMake Tools.

1. Connect the DA14531 Pmod to **Pmod 1, J19**, matching the orientation shown below. This connector carries SAU UART0, the module reset (**P013**), and RTS (**P102**, held low).
2. Connect the ICM-42670-P Pmod to **Pmod 2, J20**. This connector carries the IICA1 I2C bus and the IMU's INT1 line.
3. Connect **J10** (USB-C) to the PC for power and for programming/debugging through the on-board J-Link. See the [FPB-RA0L1 user's manual](https://www.renesas.com/fpb-ra0l1) for board details.

<img src="images/FPB-RA0L1_hardware_setup.jpg" alt="FPB-RA0L1 with the ICM-42670-P Pmod on Pmod 2 and the DA14531 Pmod on Pmod 1" width="500">

| Function | RA0L1 pin | Connector |
|---|---|---|
| DA14531 UART RX (`RXD0`) | P100 | Pmod 1 (J19) |
| DA14531 UART TX (`TXD0`) | P101 | Pmod 1 (J19) |
| DA14531 reset | P013 | Pmod 1 (J19) |
| DA14531 RTS (held low) | P102 | Pmod 1 (J19) |
| IMU I2C SDA (`SDAA1`) | P407 | Pmod 2 (J20) |
| IMU I2C SCL (`SCLA1`) | P408 | Pmod 2 (J20) |
| IMU INT1 (`IRQ6`) | P409 | Pmod 2 (J20) |
| LED2 PWM (`TO02`) | P104 | On board |

### Building via CLI

Check the `CMakePresets.json` file for preset configuration. Define the related environment variables or create your own `CMakeUserPresets.json` file for your system. Required variables:

- `RASC_EXE_PATH`: path of the FSP Smart Configurator executable
- `ARM_LLVM_TOOLCHAIN_PATH`: path of the toolchain's binary directory
- If Ninja is not in the `PATH`, `CMAKE_MAKE_PROGRAM` should point to the Ninja executable file path

The supplied presets use schema version 10, requiring [CMake 3.31 or later](https://cmake.org/cmake/help/v3.31/manual/cmake-presets.7.html). Choose Debug or Release.

Configure with `cmake --preset <config preset name>`:

```sh
cmake --preset DebugCI
cmake --preset ReleaseCI
```

Build with `cmake --build --preset <build preset name>`:

```sh
cmake --build --preset DebugCI
cmake --build --preset ReleaseCI
```

Build output is written to `build/Debug` or `build/Release`. Program the generated ELF through the J-Link debugger on J10, then resume execution. A connected debug session prevents real Software Standby, so end the session and power-cycle the board before checking low-power behavior.

### Configuring via Visual Studio Code presets

- Define the environment variables needed in `CMakePresets.json`, or, if the Renesas Platform Extension is installed, let it create `CMakeUserPresets.json` for your environment.
- Select a configure preset and click **Build** in the VS Code status bar.

### Configuring via Visual Studio Code kits

- Set `ARM_LLVM_TOOLCHAIN_PATH` as an environment variable before starting VS Code, or set it in `.vscode/cmake-kits.json`.
- Set `RASC_EXE_PATH` to the path of the FSP Smart Configurator executable.
- Select one of the **ARM LLVM** kits (`ARM LLVM - Ninja`, `ARM LLVM - MinGW Makefiles`, or `ARM LLVM - Unix Makefiles`) in the VS Code status bar.
- Avoid spaces in the toolchain and project paths, as CMake and the other build tools might interpret them as delimiters.

Example (Windows Command Prompt):

```bat
set ARM_LLVM_TOOLCHAIN_PATH=/your/toolchain/bin/path
set RASC_EXE_PATH=/your/smart/configurator/path
cd /your/project/location
code .
```

Alternatively, open the workspace file with `code RA0L1_Motion.code-workspace`. Then click **Build** in the VS Code status bar.

### Switching between CMake kits and presets in VS Code

- Set `"cmake.useCMakePresets"` to `"never"` to enable kits.
- Set `"cmake.useCMakePresets"` to `"always"` to enable presets.
- Set `"cmake.useCMakePresets"` to `"auto"` to enable presets when preset JSON files exist.

This project's `.vscode/settings.json` sets `"cmake.useCMakePresets"` to `"never"`, so VS Code uses kits by default.

## Desktop viewer and demonstration

### RA0L1 Motion Viewer

[`gui_script`](gui_script) contains the RA0L1 Motion Viewer, a Python desktop app built with bleak, PySide6, and pyqtgraph. It scans for the board's advertisements without connecting, decodes each X/Y/Z sample, and shows:

- live X, Y, Z, and |a| readouts in g, with a **CLIP** badge at the ±2 g limit;
- a rolling plot with a selectable time window, pause, and pan/zoom;
- the motion state (**In motion** or **Still**) and the signal state (**Receiving** or **No signal**), with RSSI and packet rate in the status bar;
- CSV recording of every received advertisement.

It runs on Windows either as `gui_script\release\RA0L1 Motion Viewer.exe` or with Python 3.11 or newer. From the `gui_script` folder, after the one-time setup:

```powershell
.venv\Scripts\python app.py          # listen for the board
.venv\Scripts\python app.py --sim    # simulated board, no hardware needed
```

See [`gui_script/GUI_README.md`](gui_script/GUI_README.md) for setup, all options, the CSV format, the console scanner, tests, and rebuilding the .exe.

![RA0L1 Motion Viewer receiving live data from the board](images/motion_viewer_gui.png)

### Verify the application

With the debugger disconnected, move the board: LED2 brightens with motion and fades out about 2 seconds after it stops. The viewer should show **Receiving** within a few seconds, about (0, 0, +1 g) with the board lying flat, **In motion** while it moves, and **Still (Software Standby)** once it settles. Windows typically receives only one or two advertisements per second, so expect a point or two per second on the plot.

If nothing is received, check that the DA14531 Pmod is seated on J19 as shown above and that Bluetooth is turned on; `gui_script/tools/scan_console.py` lists every advertisement it receives. Very slow tilts stay below the 50 mg wake-on-motion threshold and don't wake the board.
