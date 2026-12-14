# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.0.0] - 2026-12-15

This release turns the suite into a **FuryCube G1** (Evision VS11M17A platform, `320f:226e` wired /
`320f:226f` 2.4 GHz dongle) configuration tool, reverse-engineered from scratch from `G1 MOUSE.exe`.
All G11 compatibility is dropped: the G1 has no RGB lighting and no Fire key, and it uses a
memory-access protocol instead of feature reports.

### Changed
- **New wire protocol** (`furycube_g1.protocol`): a single 64-byte vendor output report (report id
  `0x04`, interface exposing collection page `0xFF1C` usage `0x92`) carries a 63-byte frame —
  command, 16-bit little-endian sum checksum over bytes 3..63, sub-function, size, 16-bit offset,
  status, and a 55-byte payload. Sub-functions: `1` begin, `2` commit, `3` read header (magic
  `0x559A`), `4` write header, `5` read region, `6` write the 21-byte settings blob at
  `profile*64`, `7` macro table (512 bytes), `9` write region, `0x1B` macro detail, `0xAA` readiness
  probe, `0x12` firmware version.
- **Controller** opens sessions, matches the echoed sub-function per exchange with up to 4 retries
  (the 2.4 GHz radio needs them), reads/writes regions chunked to the link limit (55 wired / 24
  over 2.4 GHz), and reports the header's configured state.
- **Settings model**: 5 DPI stages with independent X/Y resolution and enable flags, polling rate
  (125/250/500/1000 Hz), debounce (6/8/12 ms), lift-off distance (1/2 mm), ripple control, linear
  calibration, X/Y toggle, and four wireless sleep timers.
- **Key remapping** on the vendor key list (`key_0`…`key_10`) with named actions, keyboard shortcuts
  (`0x16<<16 | key | mod`) and macro triggers (`0x12<<16 | slot`), plus the Left-Click safety guard.
- **GUI**: four pages (DPI, Buttons, Performance, Macros); the lighting and fire pages are gone.
- **CLI**: `set` gained `--sleep-24g/--sleep-ble/--ripple/--linear`, lost `--fire-delay` and
  `--light-mode`; `status` prints link type, firmware, header state and sleep timers.
- **Input helper**: auto-click removed (no Fire key), scroll multiplier kept; matches the G1's
  evdev node by vendor id.

### Added
- `docs/protocol.md` rewritten for the frame protocol; `docs/reverse-engineering.md` documents the
  IDA method and the unconfigured-memory hardware state.
- Android app: protocol package, session-based USB-OTG/BLE transports, power-timers UI, and 16 JVM
  unit tests mirroring the Python suite.

### Removed
- G11 feature-report codecs, RGB tables, button-map packets, telemetry battery decoding, and every
  G11 test fixture.

## [1.1.0] - 2026-12-07

G11 release: Android companion app (BLE, USB-OTG, LAN bridge, simulator), `furycube-g1 serve`
bridge, mockups and CI Android job.

## [1.0.0] - 2026-12-07

G11 release: feature-report protocol (`0x03`–`0x09`, `0x0C`, `0xA0`), PyQt6 app, input helper,
CLI, Linux packaging, and 44 tests.
