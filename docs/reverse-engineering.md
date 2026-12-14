# How the protocol was reverse-engineered

This page documents the method, so that the work can be reproduced, audited, and repeated for other
FuryCube models. The result of the analysis is the [protocol reference](protocol.md).

## Legal and ethical notes

* The goal is **interoperability**: letting an owner configure hardware they bought on an operating
  system the vendor does not support.
* **No vendor code or binaries are redistributed.** Only facts about the wire protocol (report ids, byte
  layouts, lookup values) and independently written code are published. The vendor installer, DLLs and
  decompiler output stay on the analyst's machine (they are git-ignored).
* Nothing here bypasses authentication, licensing or any protection; the mouse accepts these reports
  from any host.

## Inputs

| Artefact                                   | What it is                                              |
| ------------------------------------------ | ------------------------------------------------------- |
| `FURYCUBE_HUB_Setup_*.exe`                 | Inno Setup 6.1 installer of the vendor's Windows app    |
| `app/FURYCUBE.exe` (≈ 930 KiB)             | MSVC + DuiLib GUI, contains all UI and protocol logic   |
| `app/hiddriver_1..5.dll`                   | Thin wrappers over `HID.DLL` (`SetFeature`, `GetFeature`, `Hid_Read`, `Hid_Write`) |
| `app/res/MS/MS_2/*.xml`, `res/lan/EN.xml`  | UI layout and strings of the G11 page (`MS_2`)          |
| `Update.exe`                               | Firmware updater built on `hidapi.dll`                  |
| Vendor WebHID page (`inputdrv.com`)        | Confirms feature set and device id                      |

## Method

1. **Unpack** the installer with `innoextract` (no code is executed).
2. **Static triage** with [`tools/analyze_pe.py`](../tools/analyze_pe.py): export/import tables and
   strings. `hiddriver_*.dll` turned out to be trivial wrappers, so the protocol had to live in
   `FURYCUBE.exe`.
3. **Locate the G11 page.** UI strings (`ms_2_*`, `fire_click_*`, `light_*`) identified the `MS_2` /
   `CMS_2_Page` class; its 91 member functions were decompiled with **Ghidra** (headless).
4. **Follow the data.** For every UI control the handler was traced down to the function that fills a
   report buffer, which gave the report ids, sizes, field offsets and checksum rule. Lookup tables
   (DPI register bytes, button action codes) were read straight out of `.rdata`.
5. **Verify on hardware** using only reads first, then writes of known-good values:
   * `HIDIOCGRDESC` to map the dongle's four interfaces and find the vendor feature channel;
   * write a report, then read it back through the query/`GetFeature` exchange and compare;
   * `furycube-g1 monitor` / `evtest` to watch what each button really emits.
6. **Encode what was learned as tests** (`tests/test_protocol.py`) so regressions are caught without
   hardware.

## Notable discoveries

| Finding | How it surfaced |
| ------- | --------------- |
| `GetFeature` needs an `A0` query first, and the response header is one byte shorter than the write header | A direct read returned zeros; tracing the vendor reader showed the query + delay |
| An idle mouse echoes the query instead of data | A "read" briefly produced an all-disabled button map; fixed by validating id and checksum |
| *Disabled* = `01`, *Left Click* = `02` (not `00`/`01`) | Right click behaved as left click; the full action table in `.rdata` showed there is no slot shift |
| Fire action sends one click only | `evtest` showed a single press/release per hold; solved with a software auto-click helper |
| No scroll-speed register exists | Searched all report builders and UI strings; implemented as an input multiplier |

## Reproducing for another model

1. Plug the device in, run `furycube-g1 probe --all --raw` and note VID/PID and feature reports.
2. Unpack the vendor installer and look for the `MS_<n>` page whose strings match your model
   (`option_device_<n>` in `main.xml`).
3. Decompile that class and compare it with the G11 report builders; most models share the framing.
4. Add the new constants to `protocol/` and open a pull request with a hardware report.

Tools used: `innoextract`, Ghidra (headless analyser), Python 3, `evtest`, `lsusb`.
