# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-12-07

### Added
- **Android Companion App (`android/`, Kotlin + Jetpack Compose)** verified on Android 13:
  - Responsive 4-tab Material 3 UI (`Home`, `Buttons`, `Tune`, `More`) with adaptive phone bottom navigation and tablet/landscape navigation rail.
  - **Bluetooth LE Direct Transport** (`BluetoothMouseTransport`): live BLE scanner with animated radar pulse, Android 12/13 runtime permissions, Battery Service (`0x180F`) readout, and HID-over-GATT / vendor characteristic discovery.
  - **USB-OTG Direct HID Transport** (`UsbOtgTransport`) for the `1d57:fa60` / `fa65` / `2047` dongle or wired cable.
  - **Linux Wi-Fi / Emulator Bridge Transport** (`LanBridgeTransport`) + **Offline Hardware Register Simulator** (`SimulatorTransport`).
  - Interactive G11 mouse hero visual with live RGB halo & battery arc, clickable 9-button hotspot diagram with bottom-sheet editor, live Fire Auto-Click CPS test pad, interactive DPI sensitivity pad, 12-effect RGB Studio, 8-slot onboard Macro editor, JSON profile sync, and live HID Packet Inspector.
- **Linux Companion Bridge Server (`furycube-g1 serve`)**:
  - Multi-threaded HTTP/JSON API + UDP LAN auto-discovery beacon with optional `--pin` authentication.
- **Showcase Mockups & Tooling**:
  - Added triple-phone showcase (`docs/android-mockup.png`), `tools/make_android_mockup.py`, Android Gradle wrapper (`android/gradlew`), and CI Android build + test job.

## [1.0.0] - 2026-12-07

### Added
- **Reverse-engineered FuryCube G1 HID protocol** (`furycube_g1.protocol`):
  - Full support for `0x04` (8 DPI stages 50–22,000 DPI, per-stage RGB, LOD, Ripple Control, Angle Snap, Motion Sync).
  - Full support for `0x05` (12 RGB lighting modes, brightness, speed, idle dim timer 0.5–30 min, deep sleep 1–60 min, key debounce 4–50 ms).
  - Full support for `0x06` (125 / 250 / 500 / 1000 Hz polling rate) and `0x07` (Keys 2+4 lighting hotkey toggle).
  - Full support for `0x08` (18-slot button remapping for all 9 physical controls, Fire delay 10–250 ms, custom keyboard shortcuts, onboard macro triggers, plus Left-Click safety guard).
  - Full support for `0x09` (3-chunk onboard macro upload) and `0x03` (live battery/DPI/polling/lighting telemetry).
- **Native PyQt6 desktop app** (`furycube-g1-hub`) with a clean flat dark UI, interactive clickable G11 photo diagram, DPI stage editor, performance controls, lighting & power management, onboard macro editor, profile import/export, and sticky unsaved-changes bar.
- **Software input helper** (`furycube_g1.input_daemon`) using `evdev` + `uinput` for true hold-to-autoclick on the Fire button and a 1x–10x scroll wheel multiplier.
- **CLI tool** (`furycube-g1`) with `status`, `set`, `reset`, `scroll`, `probe`, and `monitor` sub-commands.
- **Linux packaging** (`packaging/99-furycube-g1.rules`, desktop launcher, icon, autostart helper, and `install.sh`).
- **Documentation & tests**: protocol spec, reverse-engineering write-up, architecture overview, troubleshooting guide, and 44 unit/smoke tests.
