# How the protocol was reverse-engineered

This page documents the method, so that the work can be reproduced, audited, and repeated for other
Evision/FuryCube mice. The result of the analysis is the [protocol reference](protocol.md).

## Legal and ethical notes

* The goal is **interoperability**: letting an owner configure hardware they bought on an operating
  system the vendor does not support.
* **No vendor code or binaries are redistributed.** Only facts about the wire protocol (frame layout,
  sub-function ids, byte layouts, lookup values) and independently written code are published. The
  vendor installer, DLLs, IDA database and decompiler output stay on the analyst's machine (they are
  git-ignored under `reference/`).
* Nothing here bypasses authentication, licensing or any protection; the mouse accepts these frames
  from any host.

## Inputs

| Artefact | What it is |
| ---------------------------------------- | --------------------------------------------- |
| `G1 MOUSE.exe` (≈ 3 MiB, MSVC + DuiLib)  | Vendor Windows app for the G1 (Evision VS11M17A platform) |
| `res/`, `Skin/` (XML)                    | UI layout (`mousedevice.xml`, `Mouse.json`) and language strings |
| `hiddriver_*.dll`                        | Thin wrappers over `HID.DLL`; not needed — all I/O is in the exe |
| Live hardware `320f:226e` / `320f:226f`  | Wired and 2.4 GHz dongle interfaces |

The vendor app ships as an installable directory (no Inno Setup extraction needed); a copy lives in
`reference/vendor/`, git-ignored.

## Method

1. **Static triage**: strings of `G1 MOUSE.exe` found the UI page names and the default-data block
   (`DefaultData`) holding the factory profile. The DuiLib XML (`mousedevice.xml`, `Mouse.json`)
   gave the button key list (`key_0` … `key_10`) and every UI label.
2. **IDA Pro 9.4 (headless, `idat -A -S`)** scripts in `reference/analysis/ida_*.py`:
   * locate the report builders by following the UI handlers (slider/slot callbacks) down to the
     buffer writes;
   * the key discovery: unlike previous models, the G1 builds **one 64-byte output report** that
     carries a sub-function-selectable memory-access frame — there are no per-feature reports;
   * read the frame layout straight out of the builder's stack initialization: command, 16-bit
     little-endian sum checksum over bytes 3..63, sub-function, size, 16-bit offset, status, payload.
3. **Sub-function map** from the call graph: `1` session begin, `2` commit, `3` read header,
   `4` write header, `5` read region, `6` write settings, `7` macro table, `9` write region,
   `0x1B` macro detail, `0xAA` readiness probe, `0x12` firmware version.
4. **Verify on live hardware** with `reference/analysis/g1_protocol_probe.py`:
   * enumerate `/dev/hidraw*`, parse report descriptors, and identify the config channel by the
     vendor collection page `0xFF1C` usage `0x92` (interface 1);
   * send the ready probe, open a session, read the header (magic `0x559A`) and the profile region;
   * confirm the dongle forces the checksum high byte to `0xFF` in responses (frames still validate
     because the checksum is only matched on writes);
   * `furycube-g1 monitor` to watch input reports.
5. **Encode what was learned as tests** (`tests/test_protocol.py`) so regressions are caught without
   hardware.

## Limits of this analysis

The frame protocol above was confirmed directly against the device (ready probe, header read,
region reads, settings writes and the firmware read all behave as documented) **without** capturing
the vendor application's own traffic:

* `G1 MOUSE.exe` is a 32-bit PE, and this analysis host has no `wine32` loader (only `wine64`), so
  the app cannot be launched under Wine here.
* usbmon capture additionally requires root, and the unit under test is unconfigured — the vendor
  app itself refuses to configure such units (message `0xD05(0)`), so a capture would show little
  more than its read traffic.
* Everything known about the write side therefore comes from the IDA analysis of the report
  builders (call graph from each UI handler down to the frame construction), which has been
  cross-checked against the live echo of every accepted frame.

Capturing the vendor app on a machine with wine32 and root remains a useful sanity check for the
write side, but it is not required for the reads this suite performs.

## Notable discoveries

| Finding | How it surfaced |
| ------- | --------------- |
| One report id `0x04` carries everything (no feature reports) | IDA showed a single builder used by every page |
| Checksum is a 16-bit **sum**, not a CRC, over bytes 3..63 | Traced the checksum loop in the builder |
| The vendor counts 56 payload bytes but the frame only carries 55 | A live write of 56 bytes was rejected; 55 succeeded |
| Dongle answers with checksum high byte `0xFF` | Live captures; the parser must not enforce it on responses |
| Some units have empty config memory and answer the ready probe with 0 | Live hardware + vendor app message `0xD05(0)`: the app itself refuses to configure such units |
| TE firmware version 5.9.1 is readable from feature report id 5 on interface 0 | The only reliable probe on an unconfigured unit |
| No RGB: there are no lighting sub-functions or tables | Confirmed in IDA (no lighting builders) and on hardware (no LEDs beyond the battery indicator) |

## Reproducing for another model

1. Plug the device in, run `furycube-g1 probe --all --raw` and note VID/PID and the interfaces.
2. Find the vendor page in the DuiLib XML (`mousedevice.xml`, `Mouse.json`) and the report builder
   in IDA; Evision-family mice share this frame protocol.
3. Map the sub-functions and table offsets the same way; the Python `protocol/` package isolates them.
4. Add the new constants to `protocol/tables.py` and open a pull request with a hardware report.

Tools used: IDA Pro 9.4 (headless), Python 3, `evtest`, `lsusb`.
