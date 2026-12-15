# FuryCube G1 HID protocol

This document describes the configuration protocol of the **FuryCube G1**
(a rebrand of the E-YOOSO X-44 wired/wireless gaming mouse, built on the
Evision VS11M17A platform). It was recovered by static reverse-engineering of the
vendor's Windows configuration software (`G1 MOUSE.exe`, DuiLib-based, built for
`acrox.eevision.com`) and verified against live `320f:226e` (wired) and
`320f:226f` (2.4 GHz dongle) hardware. See [reverse-engineering.md](reverse-engineering.md)
for the method.

> **Scope.** Findings were confirmed on the wired identity `320f:226e`
> ("EVISION 3-mode mouse") and the 2.4 GHz dongle `320f:226f` ("Telink 2.4G
> Wireless Receiver"). The mouse ships in three modes (wired / 2.4 GHz /
> Bluetooth); the configuration channel is the same in wired and dongle mode.

## 1. Device identification

| Mode            | VID : PID                | Notes                                            |
| --------------- | ------------------------ | ------------------------------------------------ |
| Wired           | `320f:226e`              | "EVISION 3-mode mouse", `iManufacturer` = EVISION |
| 2.4 GHz dongle  | `320f:226f`              | "Telink 2.4G Wireless Receiver"                  |
| Legacy identity | `0c45:*`                 | Recorded in the vendor `DefaultData/Mouse.json`  |

Evision Semiconductor is the chipset vendor (`0x320f`); the same VID appears on
unrelated peripherals, so match on VID **and** PID (or the collection described
below).

### USB layout (wired mode)

The device enumerates three HID interfaces; the dongle exposes the first two:

| Iface | Collections                                                         | hidraw    | Purpose                          |
| ----- | ------------------------------------------------------------------- | --------- | -------------------------------- |
| 0     | Boot mouse, Consumer Control, GD `0x0080`, vendor page `0xFF00`     | `hidraw5` | Pointing + consumer keys + 8-byte vendor **feature** report (id 5, firmware version) |
| 1     | Boot keyboard, **vendor page `0xFF1C` usage `0x0092`**              | `hidraw6` | **Configuration channel** (report id 4, 64 bytes in/out) |
| 2     | vendor page `0xFFEF` usage `0x0000`                                 | `hidraw7` | Diagnostics: 63-byte feature report (id 5) mirrors the firmware version |

The vendor app matches devices by `(VID, PID, MI, COL, UsagePage, Usage)`; for the
G1 it demands `MI_01 & COL_02` on usage page `0xFF1C`, usage `0x0092` — i.e.
`hidraw6`. The identification table (recovered from `sub_402810`):

```text
VID=0x320F PID=0x226E MI=1 COL=2  page=0xFF1C usage=0x92   (mouse,      primary)
VID=0x320F PID=0x226E MI=0 COL=3  page=0x000C usage=0x0001 (mouse,      notification channel)
VID=0x320F PID=0x2265 MI=1 COL=2  page=0xFF1C usage=0x92   (alternate mouse)
VID=0x320F PID=0x1004 MI=1 COL=4  page=0xFF1C usage=0x92   (headset)
VID=0x0C76 PID=0x1630 MI=3 COL=0                            (mousepad)
```

## 2. Transport

Configuration uses a **64-byte HID output report** (id `0x04`) on interface 1;
responses arrive as the 64-byte **input report** with the same id.
Both directions carry 63 data bytes plus the report id (`1 + 63 = 64`).

On Linux:

* write: `os.write(fd, b"\x04" + frame)` (report id first, 64 bytes total),
* read:  `os.read(fd, 64)` — the first byte is the report id, the frame follows.

The vendor app alternates two handles on each connect (`sub_484F80`):

| Mode            | flag  | chunk size | used for                       |
| --------------- | ----- | ---------- | ------------------------------ |
| wired (default) | off   | 56         | primary handle                 |
| 2.4 GHz         | on    | 24         | secondary handle + `0xAA` ready handshake |

Over the 2.4 GHz link packets are lossy and slow (~1–2 s round trip); the vendor
app retries every command and re-opens the device when a handshake fails. Any
Linux implementation must do the same — read until a matching `subfn` arrives,
time out, retry.

## 3. Frame format

All commands use a single 63-byte frame (`sub_4818B0` transaction):

```text
offset 0      command (always 0x04 — "memory/config access")
offset 1..2   16-bit little-endian sum of bytes 3..63 (checksum)
offset 3      sub-function (echoed by the device)
offset 4      byte count of this chunk
offset 5..6   16-bit little-endian offset
offset 7      status in responses (0 = OK, 0xFF / 0xFE = error)
offset 8..62  payload (up to 55 bytes; 56 in wired mode)
```

The device echoes `cmd`, `cs_lo`, `subfn`, `size`, `offset` back. In responses the
byte at offset 2 is forced to `0xFF` on the dongle (a response marker; the wired
identity echoes the request checksum) and offset 7 is the status. Data in
responses starts at offset 8.

### Sub-function map (recovered from `sub_482C30` … `sub_484CF0`)

| `subfn` | Direction | Purpose                                                        |
| ------- | --------- | -------------------------------------------------------------- |
| `0x01`  | write     | Begin configuration session (`sub_4825F0`)                     |
| `0x02`  | write     | Commit configuration session (`sub_482800`)                    |
| `0x03`  | read      | Read the 34-byte global header (`sub_482C30`)                  |
| `0x04`  | write     | Write the 34-byte global header (`sub_482F10`)                 |
| `0x05`  | read      | Read region — profiles (86 B at `profile << 7`), LED count      |
| `0x06`  | r/w       | Read report (`sub_4845F0` callers) / **write 21-byte settings** (`sub_4B90D0`, offset `profile << 6`) |
| `0x07`  | read      | Read the macro slot table (512 B)                              |
| `0x09`  | write     | Write region (macros, arbitrary offset/size) (`sub_483130`)     |
| `0x0A`  | read      | Read region, offset += `a5 * a4` (`sub_483E10`)                |
| `0x0B`  | read      | Read region with base offset (`sub_4840A0`)                    |
| `0x15`  | read      | Read region (`sub_4833F0`)                                     |
| `0x17`  | read      | Read region (`sub_483680`)                                     |
| `0x1A`  | read      | Read single block (`sub_484B00`): `size` at `offset`           |
| `0x1B`  | read      | Read macro detail area (`sub_483B60`)                          |
| `0x1C`  | write     | Device control (`sub_482A20`)                                  |
| `0xAA`  | r/w       | "Configuration ready" probe — success when response data[0] is `0xFF` (`sub_484CF0`) |
| `0x12`  | write     | Firmware update blocks (`sub_484340`, alternate transaction)   |

### Sessions

Real writes happen inside a session: send `0x01` (begin), write the blocks, send
`0x02` (commit). The vendor app always commits with `sub_482800(handle, 1)`.

## 4. Data structures

### 4.1 Global header (34 bytes, `subfn 3` / `subfn 4`)

Read into the app's state at offset 0 and parsed by `sub_4ABFA0`:

| Offset | Meaning                                                                |
| ------ | ---------------------------------------------------------------------- |
| 0–1    | Magic `0x559A` (little-endian `9A 55`) — app refuses the device without it |
| 5      | Number of macro slots (drives `3 * count` macro-table reads)           |
| 7      | Validity flag — `10` = configured                                      |
| 9–10   | Sensor model — `0x8905` (150-step DPI slider) or `0x3104`              |
| 12–13  | Maximum DPI (drives the slider upper bound)                            |

A device whose header is all zeros is "unconfigured": the vendor app sends its
window a `0xD05(0)` message and refuses to load or save settings.

### 4.2 Profile block (86 bytes, `subfn 5` read at offset `profile << 7`)

Parsed by `sub_4AC3B0`. Layout recovered so far:

| Offset | Meaning                                        |
| ------ | ---------------------------------------------- |
| 0      | Profile index                                  |
| 1      | Device/model selector                          |
| 2      | (settings byte)                                |
| 3      | Polling rate — stored as `4 - rate`            |
| 4–10   | Sensor and sleep settings                      |
| 11–12  | 16-bit value (DPI-related)                     |
| 77–84  | 16-bit DPI stage values (X/Y pairs)            |

### 4.3 Settings block (21 bytes, `subfn 6` write at offset `profile << 6`)

Written by `sub_4B90D0` on "apply". Layout (from the UI read at state offset
`0x2160` / `obj + 8560`):

| Offset | Meaning                                        |
| ------ | ---------------------------------------------- |
| 0      | Profile index (clamped to 8)                   |
| 1      | Device selector                                |
| 2      | (settings byte)                                |
| 3      | Polling rate — stored as `4 - rate`            |
| 4–20   | Sensor and sleep settings                      |

### 4.4 Macro tables

* `subfn 7` reads the **macro slot table** (512 bytes = 3 bytes per slot, up to
  170 slots). Each entry is `(key, action, arg)`; `sub_49B920` matches them
  against a 170-entry lookup table at `dword_699688`.
* `subfn 27` reads one byte of detail per slot (512 bytes).
* `subfn 9` writes both (same offsets, arbitrary chunking).

### 4.5 Lighting (non-RGB hardware)

`sub_48F6F0` reads: 1 byte at offset 0 = **LED count**, then 45 bytes at
`led * 25` per zone. On the G1 (no RGB) the LED count is `0` and every zone is
empty — an all-zero lighting region is the correct response, not an error.

### 4.6 Firmware version (feature report)

Interface 0, feature report id `5` (8 bytes on the wire) and interface 2, feature
report id `5` (64 bytes) both return `04 55 91 01 00 00 00 00` — firmware
version `5.9.1` on this unit. This read works even when the config memory is
unreachable and is the most reliable device probe.

## 5. Notifications

While the app is open, reader threads parse input reports on `MI_00 & COL_03`
(the Consumer Control collection) and dispatch on 16-bit usage values:

| Value        | Meaning                                   |
| ------------ | ----------------------------------------- |
| `0x0401/…`   | Device state changed → refresh timers     |
| `0x10xx`     | Profile/DPI stage change (`xx` = index)   |
| `0x11xx`     | Settings change (`xx >> 4` = sub-index)   |

## 6. Vendor defaults

From `DefaultData/Mouse.json` (profile template shipped with the app):

```text
Chip           : VS11M17A
DPI stages     : 5 (400/800/1600/3200/6400 default; X/Y independent)
Macro slots    : up to 170
Sleep timers   : BLE level 1/2 and 2.4G level 1/2 (1–60 min)
Debounce       : 6 / 8 / 12 ms ("Anti-Shake")
LOD            : 1 / 2 mm ("Silent Altitude")
Polling rate   : 125 / 250 / 500 / 1000 Hz
```
