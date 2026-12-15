# Architecture

```
src/furycube_g1/
├── protocol/          Pure functions and data classes, no I/O. 100 % unit-testable.
│   ├── tables.py        device identities, sub-function ids, header constants,
│   │                    key/DPI/polling tables, HID keycode table
│   ├── encoding.py      63-byte frame codec and 16-bit sum checksum
│   ├── models.py        G1Settings, MacroDef, MacroStep, TelemetryEvent (JSON round-trip)
│   ├── packets.py       builders: session, header, profile, settings, macro frames
│   └── parsers.py       parsers: status/header/profile/settings/macro decoders
├── hid/               Thin Linux hidraw layer (ioctl, no third-party deps)
│   ├── device.py        HidDevice, enumeration, write_report, config-interface discovery
│   └── descriptor.py    HID report-descriptor parser
├── controller.py      Application service: sessions, region I/O, profiles, macros
├── input_daemon.py    evdev + uinput helper: scroll-speed multiplier
├── cli.py             `furycube-g1` command
└── gui/               PyQt6 application (`furycube-g1-hub`)
    ├── theme.py         flat dark stylesheet and palette
    ├── widgets.py       MouseDiagram, ShortcutDialog, WheelGuard
    ├── workers.py       QThread wrapper so device I/O never blocks the UI
    └── window.py        main window and pages (DPI, Buttons, Performance, Macros)
```

## Layering rules

1. `protocol` imports nothing from the rest of the package and performs no I/O.
2. `hid` knows about the operating system but not about G1 settings.
3. `controller` is the only module that combines the two; the CLI and the GUI both go through it.
4. `gui` never touches `hid` directly, and slow device calls always run in a `DeviceWorker`.

These rules are what make the protocol testable without hardware and the GUI replaceable.

## Data flow

The G1 does not use feature reports for configuration. It answers one 64-byte vendor output report
(`0x04`) on the interface exposing collection page `0xFF1C` usage `0x92`, and every reply arrives
over the same report with the request's sub-function echoed back:

```
GUI widgets ──▶ G1Settings ──▶ packets.build_* ──▶ HidDevice.write_report ──▶ mouse
mouse ──▶ HidDevice.read ──▶ parsers.parse_* ──▶ G1Settings ──▶ GUI widgets
```

Access is session-based: `begin` (subfn 1) → one or more `write_settings` / `write region`
(subfn 6 / 9) frames → `commit` (subfn 2). Reads (`read header` subfn 3, `read region` subfn 5,
macro table subfn 7) work without a session. The controller's `_exchange()` matches the echoed
sub-function and retries up to `READ_RETRIES` times, which the 2.4 GHz radio link needs.

Profiles are `G1Settings.to_dict()` JSON files in `~/.config/furycube-g1/profiles/`, macros live in
`macros.json`, and the helper's last settings in `daemon.json`.

## Input helper

The G1 firmware has no scroll-speed register, so `input_daemon` grabs the pointer's evdev node,
forwards every event to a virtual `uinput` device and multiplies wheel events 1x–10x. It needs read
access to the `event*` node and write access to `/dev/uinput`, which the udev rule grants to the
logged-in user. (The G11's auto-click helper was dropped — this mouse has no Fire key and its
firmware repeats clicks natively once a macro is bound.)

## Adding support for a new setting

1. Add the field to `G1Settings` (and `to_dict` / `from_dict`).
2. Extend `settings_blob()` in `controller.py` and its parser in `parsers.py`.
3. Add a round-trip test in `tests/test_protocol.py`.
4. Expose it in the GUI page and, if useful, in `cli.py`.
