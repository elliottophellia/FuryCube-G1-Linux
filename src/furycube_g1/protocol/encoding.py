"""Frame-level codecs for the FuryCube G1 configuration protocol.

The mouse and its 2.4 GHz dongle accept a single 63-byte frame (carried by the
64-byte report id 4 in both directions):

::

    byte 0      command (0x04 — memory/config access)
    byte 1..2   16-bit little-endian sum of bytes 3..63
    byte 3      sub-function (echoed by the device)
    byte 4      chunk length
    byte 5..6   16-bit little-endian offset
    byte 7      status (responses only)
    byte 8..    payload

The device is free to drop frames — especially over the radio link — so every
transaction is matched on the sub-function echo and retried by the caller.
"""

from __future__ import annotations

from .tables import CMD_MEMORY, FRAME_SIZE, PAYLOAD_MAX

__all__ = [
    "checksum16",
    "decode_frame",
    "encode_frame",
]


def checksum16(frame: bytes | bytearray) -> int:
    """16-bit little-endian sum of the frame's payload section (bytes 3..63)."""
    return sum(frame[3:FRAME_SIZE]) & 0xFFFF


def encode_frame(subfn: int, size: int = 0, offset: int = 0, payload: bytes = b"") -> bytes:
    """Build one 63-byte request frame (the report id is added by the transport).

    Args:
        subfn: Sub-function id (see :class:`furycube_g1.protocol.tables.SUBFN`).
        size: Number of bytes this chunk covers.
        offset: Byte offset inside the addressed region.
        payload: Up to 55 bytes of data.

    Returns:
        The 63-byte frame, ready to be prefixed with the report id.
    """
    if not 0 <= subfn <= 0xFF:
        raise ValueError(f"subfn out of range: {subfn}")
    if not 0 <= size <= 0xFF:
        raise ValueError(f"size out of range: {size}")
    if not 0 <= offset <= 0xFFFF:
        raise ValueError(f"offset out of range: {offset}")
    if len(payload) > PAYLOAD_MAX:
        raise ValueError(f"payload too long: {len(payload)} > {PAYLOAD_MAX}")

    frame = bytearray(FRAME_SIZE - 1)
    frame[0] = CMD_MEMORY
    frame[3] = subfn
    frame[4] = size
    frame[5] = offset & 0xFF
    frame[6] = (offset >> 8) & 0xFF
    frame[8 : 8 + len(payload)] = payload
    total = checksum16(frame)
    frame[1] = total & 0xFF
    frame[2] = (total >> 8) & 0xFF
    return bytes(frame)


def decode_frame(report: bytes) -> dict[str, int | bytes]:
    """Parse one device report (report id included) into its fields.

    The report id lives at byte 0, so the frame itself starts at byte 1.

    Returns:
        A mapping with ``cmd``, ``checksum``, ``subfn``, ``size``,
        ``offset``, ``status`` and ``payload`` keys.
    """
    if len(report) < FRAME_SIZE:
        raise ValueError(f"report too short: {len(report)}")
    frame = report[1:FRAME_SIZE]
    return {
        "cmd": frame[0],
        "checksum": frame[1] | (frame[2] << 8),
        "subfn": frame[3],
        "size": frame[4],
        "offset": frame[5] | (frame[6] << 8),
        "status": frame[7],
        "payload": bytes(frame[8:]),
    }
