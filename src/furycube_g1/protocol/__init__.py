"""Pure-Python implementation of the FuryCube G1 HID protocol (no I/O).

Everything in this package is side-effect free, so it can be unit-tested
without hardware. Hardware access lives in :mod:`furycube_g1.hid`.
"""

from .encoding import checksum16_be, decode_dpi_bytes, dpi_to_index, encode_dpi_index, index_to_dpi
from .models import G1Settings, MacroDef, MacroStep, TelemetryEvent
from .packets import (
    build_button_map_packet,
    build_dpi_sensor_packet,
    build_light_debounce_packet,
    build_macro_packets,
    build_move_wake_packet,
    build_polling_rate_packet,
    build_query_packet,
    build_sync_packet,
)
from .parsers import (
    parse_button_map_response,
    parse_dpi_sensor_response,
    parse_light_response,
    parse_polling_rate_response,
    parse_telemetry_report,
)
from .tables import (
    BUTTON_ACTIONS,
    DEFAULT_BUTTON_IDS,
    HID_KEYCODES,
    HID_KEYNAMES,
    LIGHT_MODES,
    POLLING_RATES_HZ,
    SCHEMA_VERSION,
    SOFT_FIRE_KEY,
)

__all__ = [
    "BUTTON_ACTIONS",
    "DEFAULT_BUTTON_IDS",
    "G1Settings",
    "HID_KEYCODES",
    "HID_KEYNAMES",
    "LIGHT_MODES",
    "MacroDef",
    "MacroStep",
    "POLLING_RATES_HZ",
    "SCHEMA_VERSION",
    "SOFT_FIRE_KEY",
    "TelemetryEvent",
    "build_button_map_packet",
    "build_dpi_sensor_packet",
    "build_light_debounce_packet",
    "build_macro_packets",
    "build_move_wake_packet",
    "build_polling_rate_packet",
    "build_query_packet",
    "build_sync_packet",
    "checksum16_be",
    "decode_dpi_bytes",
    "dpi_to_index",
    "encode_dpi_index",
    "index_to_dpi",
    "parse_button_map_response",
    "parse_dpi_sensor_response",
    "parse_light_response",
    "parse_polling_rate_response",
    "parse_telemetry_report",
]
