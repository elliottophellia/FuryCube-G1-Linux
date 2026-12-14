# Architecture

```
src/furycube_g1/
├── protocol/          Pure functions and data classes, no I/O. 100 % unit-testable.
│   ├── tables.py        button / lighting / key-code lookup tables, factory defaults
│   ├── encoding.py      DPI index ↔ register encoding, 16-bit checksum
│   ├── models.py        G1Settings, MacroDef, MacroStep, TelemetryEvent (JSON round-trip)
│   ├── packets.py       builders: settings → feature-report bytes
│   └── parsers.py       parsers:  feature-report bytes → settings
├── hid/               Thin Linux hidraw layer (ioctl, no third-party deps)
│   ├── device.py        HidDevice, enumeration, vendor-interface discovery
│   └── descriptor.py    HID report-descriptor parser
├── controller.py      Application service: read / apply / factory reset / macros / profiles
├── input_daemon.py    evdev + uinput helper: scroll-speed multiplier, fire auto-click
├── cli.py             `furycube-g1` command
└── gui/               PyQt6 application (`furycube-g1-hub`)
    ├── theme.py         flat dark stylesheet and palette
    ├── widgets.py       MouseDiagram, ShortcutDialog, WheelGuard
    ├── workers.py       QThread wrapper so device I/O never blocks the UI
    └── window.py        main window and pages
```

## Layering rules

1. `protocol` imports nothing from the rest of the package and performs no I/O.
2. `hid` knows about the operating system but not about G11 settings.
3. `controller` is the only module that combines the two; the CLI and the GUI both go through it.
4. `gui` never touches `hid` directly, and slow device calls always run in a `DeviceWorker`.

These rules are what make the protocol testable without hardware and the GUI replaceable.

## Data flow

```
GUI widgets ──▶ G1Settings ──▶ packets.build_* ──▶ HidDevice.set_feature ──▶ mouse
mouse ──▶ HidDevice.get_feature ──▶ parsers.parse_* ──▶ G1Settings ──▶ GUI widgets
```

Profiles are `G1Settings.to_dict()` JSON files in `~/.config/furycube-g1/profiles/`, macros live in
`macros.json`, and the helper's last settings in `daemon.json`. Profiles carry a `schema_version`;
old versions are migrated on load.

## Input helper

The firmware cannot repeat clicks or change the scroll speed, so `input_daemon` grabs the pointer's
evdev node, forwards every event to a virtual `uinput` device, multiplies wheel events and, while the
Fire button (mapped to `F24`) is held, injects left-click press/release pairs at the configured interval.
It needs read access to the `event*` node and write access to `/dev/uinput`, which the udev rule grants
to the logged-in user.

## Adding support for a new setting

1. Add the field to `G1Settings` (and `to_dict` / `from_dict`).
2. Extend the relevant `build_*` function and its `parse_*` counterpart.
3. Add a round-trip test in `tests/test_protocol.py`.
4. Expose it in the GUI page and, if useful, in `cli.py`.
