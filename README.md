<div align="center">
  <img src="docs/banner.png" alt="Reverse Engineering FuryCube G1 Linux" width="100%" />

  <h1>FuryCube G1 Hub — Linux &amp; Android</h1>
  <p>
    Open-source Linux configuration suite, Android companion app, &amp; reverse-engineered HID protocol for the
    <strong>FuryCube G1</strong> wireless/wired gaming mouse (PAW3311).
  </p>

  <p>
    <a href="https://github.com/DimNih/FuryCube-G1-Linux/actions/workflows/ci.yml">
      <img src="https://github.com/DimNih/FuryCube-G1-Linux/actions/workflows/ci.yml/badge.svg" alt="CI" />
    </a>
    <a href="https://github.com/DimNih/FuryCube-G1-Linux/releases">
      <img src="https://img.shields.io/github/v/release/DimNih/FuryCube-G1-Linux?color=5e6ad2" alt="Release" />
    </a>
    <a href="LICENSE">
      <img src="https://img.shields.io/badge/license-MIT-4cb782" alt="MIT License" />
    </a>
    <img src="https://img.shields.io/badge/python-3.10%2B-blue" alt="Python 3.10+" />
    <img src="https://img.shields.io/badge/android-8.0%2B%20(API%2026%2B)-5e6ad2" alt="Android 8.0+" />
  </p>
</div>

---

**FuryCube G1 Hub** replaces the Windows-only `FURYCUBE HUB` software with a clean, native **PyQt6 desktop app**, **CLI (`furycube-g1`)**, and a full **Kotlin + Jetpack Compose Android app** (`com.dimnih.furycubeg1`). Every HID report, lookup table, and checksum was recovered by static reverse-engineering of the vendor binary and verified directly against real `1d57:fa60` hardware.

## Features

| Area | Capabilities |
| :--- | :--- |
| **9-Key Button Remapping** | Interactive clickable G11 diagram for Left, Right, Middle, Forward, Backward, DPI, Fire, Scroll Up, and Scroll Down (`Report 0x08`), with a Left-Click safety guard. |
| **Hold-to-AutoClick & Scroll Speed** | Software `evdev` + `uinput` helper (`furycube_g1.input_daemon`) delivering true hold-to-repeat Fire auto-click (10–250 ms) and a 1x–10x scroll wheel multiplier. |
| **8-Stage DPI & Sensor** | 50–22,000 DPI (`PAW3311`), per-stage RGB LED colors, Lift-Off Distance (1 / 2 mm), Motion Sync, Angle Snap, Ripple Control, and Key Debounce (4–50 ms). |
| **Polling Rate & RGB Power** | 125–1000 Hz (`Report 0x06`), 12 RGB effects (`LED Off` to `Marquee 2`), Brightness, Speed, Dim Timer (0.5–30 min), and Deep Sleep (1–60 min). |
| **Onboard Macros & Telemetry** | 8 hardware macro slots (`Report 0x09`), live battery/DPI/lighting telemetry (`Input Report 0x03`), JSON profile import/export, and one-click factory reset. |
| **Android Companion App** | Direct **Bluetooth LE** scanning + GATT, **USB-OTG** HID control, **Linux LAN Bridge** (`furycube-g1 serve`), and built-in **Hardware Simulator**. |

---

## Android Companion App (Kotlin + Jetpack Compose)

<div align="center">
  <img src="docs/android-mockup.png" alt="FuryCube G1 Android Companion App Mockup" width="100%" />
</div>

### Highlights
- **3 Hardware Transports + Simulator:**
  1. **Bluetooth LE (Direct):** Scans nearby `G11*` mice with live radar animation, reads battery level (`0x180F`), and discovers BLE GATT characteristics.
  2. **Linux Wi-Fi / Emulator Bridge:** Pairs wirelessly with `furycube-g1 serve` on your Linux PC (auto-discovers on LAN via UDP port `8766` or `10.0.2.2:8765` on the Android Emulator).
  3. **USB-OTG Direct HID:** Plug the `1d57:fa60` / `fa65` / `2047` dongle or USB cable straight into your phone with automatic `usb_device_filter` prompt.
- **Interactive Controls:** Tap hotspots directly on the G11 photo to open the quick editor sheet, test Fire Auto-Click CPS in real time on the touch pad, preview DPI speed on the drag pad, and watch live RGB animations on the mouse hero visual.
- **Install from Release:** Download **`FuryCube-G1-Hub-v1.1.0-android.apk`** from the [Releases](https://github.com/DimNih/FuryCube-G1-Linux/releases) page, or build from source:
  ```bash
  cd android
  ./gradlew assembleDebug    # or ./gradlew testDebugUnitTest
  ```

---

## Linux Desktop Screenshots

| Buttons & Interactive Diagram | DPI Stages |
| :---: | :---: |
| ![Buttons](docs/screenshots/buttons.png) | ![DPI](docs/screenshots/dpi.png) |

| Lighting & Power | Macros |
| :---: | :---: |
| ![Lighting](docs/screenshots/lighting.png) | ![Macros](docs/screenshots/macros.png) |

## Quick Start (Linux)

### 1. Install the package

```bash
git clone https://github.com/DimNih/FuryCube-G1-Linux.git
cd FuryCube-G1-Linux

# Recommended: isolated install with GUI support
python3 -m pip install --user ".[gui]"
# Or install the pre-built wheel from GitHub Releases!
```

### 2. Install udev rules & desktop launcher

```bash
sudo ./packaging/install.sh
```

Unplug and re-plug your 2.4 GHz dongle (`1d57:fa60`) so the `udev` permissions take effect, then launch `furycube-g1-hub`.

> **Note:** On Debian/Ubuntu, if Qt fails to start with an `xcb` error, install `sudo apt install libxcb-cursor0`.

## CLI Usage (`furycube-g1`)

```bash
# Read current settings directly from the mouse
furycube-g1 status

# Update DPI, polling rate, LOD, debounce, or auto-click interval
furycube-g1 set --dpi 1600 --rate 1000 --lod 1 --debounce 8 --fire-delay 20

# Start the Linux LAN/Wi-Fi bridge for the Android app
furycube-g1 serve --host 0.0.0.0 --port 8765

# Control the background input helper (scroll speed + auto-click)
furycube-g1 scroll start --multiplier 3 --fire-ms 20
furycube-g1 scroll status

# Restore factory defaults (buttons, DPI, sensor, lighting)
furycube-g1 reset
```

## Documentation

- [HID Protocol Specification](docs/protocol.md) — byte-level layout of reports `0x03`–`0x09`, `0x0C`, and `0xA0`, checksums, and DPI tables.
- [Reverse Engineering Notes](docs/reverse-engineering.md) — methodology, Ghidra analysis, and how to port other FuryCube models.
- [Architecture](docs/architecture.md) — layered package structure (`protocol`, `hid`, `controller`, `input_daemon`, `bridge`, `gui`).
- [Troubleshooting](docs/troubleshooting.md) — common `hidraw`, `uinput`, Bluetooth, and Qt fixes.

## Project Structure

```text
FuryCube-G1-Linux/
├── src/furycube_g1/
│   ├── protocol/        # Pure-Python HID codecs, tables, models (zero I/O)
│   ├── hid/             # Linux hidraw ioctl wrapper & descriptor parser
│   ├── gui/             # Flat dark PyQt6 desktop app
│   ├── bridge.py        # HTTP/JSON + UDP discovery bridge for Android
│   ├── controller.py    # Device I/O, profiles, macros
│   ├── input_daemon.py  # evdev + uinput helper (auto-click & scroll speed)
│   └── cli.py           # furycube-g1 CLI
├── android/             # Kotlin + Jetpack Compose Android app (BLE, OTG, Bridge)
├── packaging/           # udev rules, .desktop files, icon, install.sh
├── docs/                # Protocol docs, desktop banner, Android mockup, screenshots
├── tests/               # pytest unit, bridge & headless GUI tests
└── tools/               # PE analyzer, banner, mockup & screenshot generators
```

## Development

```bash
make dev        # editable install with pytest + ruff
make test       # run unit, bridge & headless GUI tests
make lint       # run ruff check
make banner     # regenerate docs/banner.png from the live GUI
```

## Disclaimer & Legal

This is an independent open-source interoperability project and is not affiliated with FuryCube. No vendor binaries, DLLs, or decompiled outputs are redistributed in this repository.

## License

Licensed under the [MIT License](LICENSE).
