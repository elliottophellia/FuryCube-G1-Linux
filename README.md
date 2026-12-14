<div align="center">
  <img src="docs/banner.png" alt="Reverse Engineering FuryCube G1 Linux" width="100%" />

  <h1>FuryCube G1 Hub — Linux &amp; Android</h1>
  <p>
    Open-source Linux configuration suite, Android companion app, &amp; reverse-engineered HID protocol for the
    <strong>FuryCube G1</strong> wireless/wired gaming mouse (Evision VS11M17A platform, PAW3311 sensor).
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

**FuryCube G1 Hub** replaces the Windows-only `E-YOOSO X-44 LITE` software with a native **PyQt6 desktop app**, a **CLI (`furycube-g1`)**, and a **Kotlin + Jetpack Compose Android app** (`com.dimnih.furycubeg1`). The G1 is a **non-RGB** mouse: instead of feature reports it exposes a **memory-access protocol** over a 64-byte vendor output report on hidraw interface 1. Every sub-function, frame field, and encoding in this repo was recovered by statically reverse-engineering the vendor binary in IDA and verified against live `320f:226e` (wired) and `320f:226f` (2.4 GHz dongle) hardware.

## Features

| Area | Capabilities |
| :--- | :--- |
| **Key Remapping** | Clickable diagram for the 7 primary keys (Left, Right, Middle, Forward, Backward, DPI+, DPI−) plus keyboard shortcuts and macro triggers, with a Left-Click safety guard. |
| **5-Stage X/Y DPI** | 50–26,000 DPI per stage with independent horizontal/vertical resolution, active-stage selection, and stage enable toggles. |
| **Sensor & Power** | 125–1000 Hz polling, debounce (6/8/12 ms), lift-off distance (1/2 mm), ripple control, linear calibration, and the 2.4 GHz / Bluetooth idle and deep-sleep timers. |
| **Onboard Macros** | Macro slot table (sub-function 7) and detail reads/writes, JSON macro profiles, macro upload from the GUI or CLI. |
| **Scroll-Speed Helper** | Software `evdev` + `uinput` helper (`furycube_g1.input_daemon`) providing a 1x–10x scroll wheel multiplier — the G1 firmware has no scroll-speed register. |
| **Android Companion App** | Direct **USB-OTG** HID control, **Linux LAN Bridge** (`furycube-g1 serve`), **Bluetooth LE** for battery level, and a built-in **hardware simulator**. |

---

## Android Companion App (Kotlin + Jetpack Compose)

### Highlights
- **3 Hardware Transports + Simulator:**
  1. **USB-OTG Direct HID:** Plug the G1 or its dongle (`320f:226e` / `320f:226f`) straight into your phone with an automatic `usb_device_filter` prompt; the session protocol (open → write sub-function frames → commit) runs over HID control transfers.
  2. **Linux Wi-Fi / Emulator Bridge:** Pairs with `furycube-g1 serve` on your Linux PC (auto-discovered on LAN via UDP port `8766`, or `10.0.2.2:8765` on the Android Emulator).
  3. **Bluetooth LE (Direct):** Scans for the G1 in BT mode, reads battery level (`0x180F`), and writes configuration over GATT.
- **Interactive Controls:** Tap hotspots on the G1 photo to open the quick editor sheet, drag the DPI pad to feel the active stage, and preview every frame in the packet inspector.
- **Install from Release:** Download **`FuryCube-G1-Hub-v1.2.0-android.apk`** from the [Releases](https://github.com/DimNih/FuryCube-G1-Linux/releases) page, or build from source:
  ```bash
  cd android
  ./gradlew assembleDebug    # or ./gradlew testDebugUnitTest
  ```

---

## Linux Desktop Screenshots

| DPI Stages | Buttons |
| :---: | :---: |
| ![DPI](docs/screenshots/dpi.png) | ![Buttons](docs/screenshots/performance.png) |

| Performance & Power | Macros |
| :---: | :---: |
| ![Performance](docs/screenshots/performance.png) | ![Macros](docs/screenshots/macros.png) |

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

Unplug and re-plug the mouse so the `udev` permissions take effect, then launch `furycube-g1-hub`.

> **Note:** On Debian/Ubuntu, if Qt fails to start with an `xcb` error, install `sudo apt install libxcb-cursor0`.

## CLI Usage (`furycube-g1`)

```bash
# Read the live configuration (link type, firmware, header, profile)
furycube-g1 status

# Update DPI, polling rate, LOD or debounce of the active stage
furycube-g1 set --dpi 1600 --rate 1000 --lod 1 --debounce 8

# Probe hidraw devices and their report descriptors
furycube-g1 probe --raw

# Dump raw input reports (telemetry) from one node
furycube-g1 monitor /dev/hidraw1

# Start the Linux LAN/Wi-Fi bridge for the Android app
furycube-g1 serve --host 0.0.0.0 --port 8765

# Control the background scroll-speed helper
furycube-g1 scroll start --multiplier 3
furycube-g1 scroll status

# Restore factory defaults
furycube-g1 reset
```

> **Known hardware quirk:** some G1 units ship with empty configuration memory — the device answers
> every sub-function but returns all-zero profiles and reports itself as unconfigured (`ready` probe
> fails; the vendor app refuses with message `0xD05(0)` in that state too). `furycube-g1 status`
> prints the header state so this is visible; writes are still accepted and echoed. See
> [docs/troubleshooting.md](docs/troubleshooting.md).

## Documentation

- [HID Protocol Specification](docs/protocol.md) — frame layout, sub-functions, header, profile/settings encodings, and the macro table.
- [Reverse Engineering Notes](docs/reverse-engineering.md) — methodology, IDA analysis of `G1 MOUSE.exe`, and how the protocol was confirmed on live hardware.
- [Architecture](docs/architecture.md) — layered package structure (`protocol`, `hid`, `controller`, `input_daemon`, `bridge`, `gui`).
- [Troubleshooting](docs/troubleshooting.md) — common `hidraw`, `uinput`, unconfigured-mouse, Bluetooth, and Qt fixes.

## Project Structure

```text
FuryCube-G1-Linux/
├── src/furycube_g1/
│   ├── protocol/        # Pure-Python frame codecs, tables, models (zero I/O)
│   ├── hid/             # Linux hidraw ioctl wrapper & descriptor parser
│   ├── gui/             # Flat dark PyQt6 desktop app
│   ├── bridge.py        # HTTP/JSON + UDP discovery bridge for Android
│   ├── controller.py    # Device I/O, sessions, profiles, macros
│   ├── input_daemon.py  # evdev + uinput scroll-speed helper
│   └── cli.py           # furycube-g1 CLI
├── android/             # Kotlin + Jetpack Compose Android app (OTG, BLE, Bridge)
├── packaging/           # udev rules, .desktop files, icon, install.sh
├── docs/                # Protocol docs, banner, mockup, screenshots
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

This is an independent open-source interoperability project and is not affiliated with FuryCube or Evision. No vendor binaries, DLLs, or decompiled outputs are redistributed in this repository.

## License

Licensed under the [MIT License](LICENSE).
