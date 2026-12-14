"""Parsers for the frames and reports the G1 sends back.

Everything here takes raw bytes (the report as read from hidraw, report id
included) and returns plain Python values. Parse failures raise
:class:`ProtocolError` so callers can distinguish a dropped frame from a
malformed one.
"""

from __future__ import annotations

from dataclasses import dataclass

from .encoding import decode_frame
from .models import TelemetryEvent
from .tables import (
    HEADER_MAGIC,
    HEADER_SIZE,
    HEADER_VALID,
    MAX_DPI_OFFSET,
    PROFILE_SIZE,
    SENSOR_OFFSET,
    STATUS_ERR,
    STATUS_ERR_IMAGE,
    STATUS_OK,
    SUBFN,
)

__all__ = [
    "ProtocolError",
    "DeviceNotReadyError",
    "GlobalHeader",
    "parse_global_header",
    "parse_led_count",
    "parse_macro_table",
    "parse_profile_block",
    "parse_settings_block",
    "parse_status_response",
    "parse_telemetry_report",
]


class ProtocolError(RuntimeError):
    """The device answered with a malformed or unexpected frame."""


class DeviceNotReadyError(ProtocolError):
    """The configuration controller is present but not serving memory.

    Raised when the ``0xAA`` ready probe comes back without its ``0xFF``
    confirmation byte — the mouse is usually asleep, or its configuration
    memory was never initialised.
    """


@dataclass(frozen=True)
class GlobalHeader:
    """The 34-byte global header (subfn 3 / subfn 4)."""

    magic: int
    macro_slots: int
    valid: bool
    sensor_model: int
    max_dpi: int
    raw: bytes

    @property
    def configured(self) -> bool:
        """Whether the header carries valid configuration data."""
        return self.magic == HEADER_MAGIC and self.valid


def parse_global_header(report: bytes) -> GlobalHeader:
    """Decode the response of a subfn 3 header read."""
    frame = decode_frame(report)
    _require_status(frame)
    if frame["subfn"] != SUBFN.READ_HEADER:
        raise ProtocolError(f"unexpected subfn {frame['subfn']:#04x} in header read")
    raw = bytes(frame["payload"][:HEADER_SIZE])
    if len(raw) < HEADER_SIZE:
        raise ProtocolError(f"header truncated: {len(raw)} bytes")
    return GlobalHeader(
        magic=raw[0] | (raw[1] << 8),
        macro_slots=raw[5],
        valid=raw[7] == HEADER_VALID,
        sensor_model=raw[SENSOR_OFFSET] | (raw[SENSOR_OFFSET + 1] << 8),
        max_dpi=raw[MAX_DPI_OFFSET] | (raw[MAX_DPI_OFFSET + 1] << 8),
        raw=raw,
    )


def parse_status_response(report: bytes, subfn: int) -> bytes:
    """Validate a generic response and return its payload.

    Raises :class:`ProtocolError` on a status byte other than OK.
    """
    frame = decode_frame(report)
    if frame["subfn"] != subfn:
        raise ProtocolError(f"subfn mismatch: {frame['subfn']:#04x} != {subfn:#04x}")
    _require_status(frame)
    return bytes(frame["payload"])


def parse_led_count(report: bytes) -> int:
    """Decode the LED count (subfn 5, offset 0); 0 on non-RGB hardware."""
    payload = parse_status_response(report, SUBFN.READ_REGION)
    return payload[0]


def parse_profile_block(report_chunks: list[bytes]) -> bytes:
    """Reassemble an 86-byte profile block from its response frames."""
    blob = _join_chunks(report_chunks, SUBFN.READ_REGION, PROFILE_SIZE)
    return blob


def parse_settings_block(blob: bytes) -> dict[str, int | bool]:
    """Decode the 21-byte settings block written by subfn 6.

    The byte layout follows the vendor apply handler: the polling rate is
    stored as ``4 - index``, the sensor flags as single bits.
    """
    if len(blob) < 21:
        raise ProtocolError(f"settings block truncated: {len(blob)} bytes")
    rate_raw = blob[3]
    return {
        "profile": blob[0],
        "model": blob[1],
        "flags": blob[2],
        "polling_index": 4 - rate_raw if 1 <= rate_raw <= 4 else 0,
        "debounce": blob[4],
        "lod": blob[5],
        "sensor_flags": blob[6],
    }


def parse_macro_table(report_chunks: list[bytes], count: int) -> list[tuple[int, int, int]]:
    """Decode the macro slot table into ``(key, action, arg)`` triplets."""
    blob = _join_chunks(report_chunks, SUBFN.READ_MACROS, MACRO_ENTRY_BYTES * count)
    return [
        (blob[i], blob[i + 1], blob[i + 2])
        for i in range(0, MACRO_ENTRY_BYTES * count, MACRO_ENTRY_BYTES)
    ]


def parse_telemetry_report(report: bytes) -> TelemetryEvent | None:
    """Turn a Consumer Control report into a telemetry event, if it is one.

    The reader threads of the vendor app take a 16-bit usage value from the
    consumer collection and compare it against ``0x10xx`` / ``0x11xx``.
    """
    if not report:
        return None
    usage = report[1] | (report[2] << 8) if len(report) >= 3 else 0
    return TelemetryEvent.from_usage(usage)


def _join_chunks(reports: list[bytes], subfn: int, size: int) -> bytes:
    blob = bytearray()
    for report in reports:
        frame = decode_frame(report)
        if frame["subfn"] != subfn:
            raise ProtocolError(f"subfn mismatch: {frame['subfn']:#04x} != {subfn:#04x}")
        _require_status(frame)
        take = min(frame["size"], size - len(blob))
        blob += frame["payload"][:take]
    if len(blob) < size:
        raise ProtocolError(f"region truncated: {len(blob)} of {size} bytes")
    return bytes(blob)


def _require_status(frame: dict[str, int | bytes]) -> None:
    status = int(frame["status"])
    if status == STATUS_OK:
        return
    if status == STATUS_ERR_IMAGE:
        raise ProtocolError("device rejected the frame (bad image)")
    if status == STATUS_ERR:
        raise ProtocolError("device rejected the frame")
    raise ProtocolError(f"unexpected status {status:#04x}")


#: Bytes per macro slot (kept here to avoid a tables import cycle).
MACRO_ENTRY_BYTES = 3
