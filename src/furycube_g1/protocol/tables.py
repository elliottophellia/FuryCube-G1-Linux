"""Constant lookup tables of the FuryCube G1 HID protocol.

Every value here was reverse-engineered from the vendor application
(``G1 MOUSE.exe``, the Evision/acrox configuration suite) and cross-checked
against live hardware. See ``docs/protocol.md``.

Attributes:
    VENDOR_ID: USB vendor id of the mouse platform (Evision Semiconductor).
    PRODUCT_ID_WIRED: Product id when the mouse is on its USB cable.
    PRODUCT_ID_DONGLE: Product id of the 2.4 GHz receiver.
    REPORT_ID: HID report id of the 64-byte configuration channel.
    CMD_MEMORY: Frame command byte for memory/configuration access.
    SUBFN: Sub-function ids of the configuration protocol.
    HEADER_SIZE: Length of the global configuration header.
    HEADER_MAGIC: Magic value at offset 0 of a configured device.
    HEADER_VALID: Validity flag stored in header byte 7.
    PROFILE_SIZE: Length of one profile block (read with subfn 5).
    PROFILE_STRIDE: Byte stride between profiles (subfn 5 reads).
    SETTINGS_SIZE: Length of one settings block (written with subfn 6).
    SETTINGS_STRIDE: Byte stride between profiles (subfn 6 writes).
    MACRO_ENTRY: Bytes per macro slot in the macro table.
    MACRO_SLOTS: Maximum number of macro slots (170 in the vendor app).
    MACRO_TABLE_SIZE: Size of the macro slot table.
    CHUNK_WIRED: Maximum payload bytes per frame over the cable.
    CHUNK_24G: Maximum payload bytes per frame over 2.4 GHz.
    SENSOR_MODELS: Sensor model id to display name (header bytes 9..10).
    POLLING_RATES: Polling-rate index (0..3) to Hz; the device stores
        ``4 - index``.
    DEBOUNCE_MS: Debounce ("Anti-Shake") index to milliseconds.
    LOD_MM: Lift-off distance ("Silent Altitude") index to millimetres.
    SLEEP_MINUTES: Sleep-timer index to minutes.
    KEY_KIND: Assignment kind nibble of the 57-entry key list.
    DEFAULT_KEYS: Factory key assignments (``Mouse.json`` KeyList).
    SCHEMA_VERSION: Version of the on-disk profile format.
"""

from __future__ import annotations

VENDOR_ID = 0x320F
PRODUCT_ID_WIRED = 0x226E
PRODUCT_ID_DONGLE = 0x226F

# Older firmware recorded in the vendor DefaultData/Mouse.json.
LEGACY_VENDOR_ID = 0x0C45

#: hidraw nodes carrying these (usage page, usage) form the config channel.
CONFIG_USAGE_PAGE = 0xFF1C
CONFIG_USAGE = 0x92

#: Interface 2 (usage page 0xFFEF) exposes the same version via a feature
#: report; interface 0 carries it on report id 5.
DIAG_USAGE_PAGE = 0xFFEF

REPORT_ID = 0x04
CMD_MEMORY = 0x04

FRAME_SIZE = 64
PAYLOAD_MAX = 55

HEADER_SIZE = 34
HEADER_MAGIC = 0x559A
HEADER_VALID = 10
SENSOR_OFFSET = 9
MAX_DPI_OFFSET = 12

PROFILE_SIZE = 86
PROFILE_STRIDE = 128

SETTINGS_SIZE = 21
SETTINGS_STRIDE = 64

MACRO_ENTRY = 3
MACRO_SLOTS = 170
MACRO_TABLE_SIZE = MACRO_ENTRY * MACRO_SLOTS
MACRO_DETAIL_SIZE = MACRO_SLOTS

#: The vendor app chunks at 56 bytes over the cable, counting the status
#: byte at frame offset 7; the frame itself carries 55 payload bytes.
CHUNK_WIRED = PAYLOAD_MAX
CHUNK_24G = 24

STATUS_OK = 0x00
STATUS_ERR_IMAGE = 0xFE
STATUS_ERR = 0xFF


class SUBFN:
    """Sub-function ids carried at frame byte 3."""

    BEGIN = 0x01
    COMMIT = 0x02
    READ_HEADER = 0x03
    WRITE_HEADER = 0x04
    READ_REGION = 0x05
    WRITE_SETTINGS = 0x06
    READ_MACROS = 0x07
    WRITE_REGION = 0x09
    READ_REGION_BASE = 0x0B
    READ_BLOCK = 0x1A
    READ_MACRO_DETAIL = 0x1B
    CONTROL = 0x1C
    READY = 0xAA
    FIRMWARE = 0x12


SENSOR_MODELS: dict[int, str] = {
    0x8905: "PAW3311",
    0x3104: "PAW3327",
}

POLLING_RATES: tuple[int, ...] = (125, 250, 500, 1000)

#: The vendor UI stores 4 - index in the settings/profile blocks, so a
#: raw value of 1 is 1000 Hz and 4 is 125 Hz.
POLLING_FROM_RAW: dict[int, int] = {4 - i: hz for i, hz in enumerate(POLLING_RATES)}

DEBOUNCE_MS: tuple[int, ...] = (6, 8, 12)
LOD_MM: tuple[int, ...] = (1, 2)
SLEEP_MINUTES: tuple[int, ...] = (1, 2, 3, 5, 10, 15, 30)

# Key assignment encodings from the vendor DefaultData/Mouse.json KeyList.
# Each 24-bit assignment is (kind << 16) | (param << 8) | 0 in the JSON model;
# the wire format splits it across the macro-table triplets.
KEY_DISABLED = 0xA00000
KEY_MOUSE = 0x10000  # mouse buttons: 0x100100 left, 0x100200 right, ...

#: Factory key assignments (key index -> assignment). The G1 has 9 physical
#: controls; the rest of the 57-entry list stays disabled.
DEFAULT_KEYS: dict[int, int] = {
    0: 0x100100,  # left
    1: 0x100200,  # right
    2: 0x100400,  # wheel
    3: 0x100C00,  # DPI cycle
    4: 0x100800,  # DPI shift
    5: 0x130100,  # forward
    6: 0x130200,  # backward
    7: 0x130300,  # middle
    8: 0xA04000,  # M-key
    9: 0x168C01,  # keyboard combo
    10: 0x147802,  # keyboard combo
}

DEFAULT_DPI_STAGES: tuple[tuple[int, int], ...] = (
    (400, 400),
    (800, 800),
    (1600, 1600),
    (3200, 3200),
    (6400, 6400),
)
DEFAULT_ACTIVE_STAGE = 1
DEFAULT_POLLING_RATE = 1000
DEFAULT_DEBOUNCE = 6
DEFAULT_LOD = 1

SCHEMA_VERSION = 2

#: HID keyboard usage ids used by macro/shortcut assignment (page 0x07).
HID_KEYCODES: dict[str, int] = {
    "Ctrl": 0xE0,
    "Shift": 0xE1,
    "Alt": 0xE2,
    "Super": 0xE3,
    "A": 0x04,
    "B": 0x05,
    "C": 0x06,
    "D": 0x07,
    "E": 0x08,
    "F": 0x09,
    "G": 0x0A,
    "H": 0x0B,
    "I": 0x0C,
    "J": 0x0D,
    "K": 0x0E,
    "L": 0x0F,
    "M": 0x10,
    "N": 0x11,
    "O": 0x12,
    "P": 0x13,
    "Q": 0x14,
    "R": 0x15,
    "S": 0x16,
    "T": 0x17,
    "U": 0x18,
    "V": 0x19,
    "W": 0x1A,
    "X": 0x1B,
    "Y": 0x1C,
    "Z": 0x1D,
    "1": 0x1E,
    "2": 0x1F,
    "3": 0x20,
    "4": 0x21,
    "5": 0x22,
    "6": 0x23,
    "7": 0x24,
    "8": 0x25,
    "9": 0x26,
    "0": 0x27,
    "Enter": 0x28,
    "Esc": 0x29,
    "Backspace": 0x2A,
    "Tab": 0x2B,
    "Space": 0x2C,
    "-": 0x2D,
    "=": 0x2E,
    "[": 0x2F,
    "]": 0x30,
    "\\": 0x31,
    ";": 0x33,
    "'": 0x34,
    "`": 0x35,
    ",": 0x36,
    ".": 0x37,
    "/": 0x38,
    "Caps Lock": 0x39,
    "F1": 0x3A,
    "F2": 0x3B,
    "F3": 0x3C,
    "F4": 0x3D,
    "F5": 0x3E,
    "F6": 0x3F,
    "F7": 0x40,
    "F8": 0x41,
    "F9": 0x42,
    "F10": 0x43,
    "F11": 0x44,
    "F12": 0x45,
    "Print Screen": 0x46,
    "Scroll Lock": 0x47,
    "Pause": 0x48,
    "Insert": 0x49,
    "Home": 0x4A,
    "Page Up": 0x4B,
    "Delete": 0x4C,
    "End": 0x4D,
    "Page Down": 0x4E,
    "Right": 0x4F,
    "Left": 0x50,
    "Down": 0x51,
    "Up": 0x52,
}
HID_KEYNAMES: dict[int, str] = {v: k for k, v in HID_KEYCODES.items()}
