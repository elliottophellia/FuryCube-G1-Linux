"""Low-level encoders: DPI register encoding and the 16-bit report checksum.

The mouse stores each DPI stage as an *internal index* in ``1..320``:

* ``1..200``   -> 50..10000 DPI in steps of 50,
* ``201..320`` -> 10100..22000 DPI in steps of 100.

The index is translated to a ``(register byte, range flag, high bit)`` triple by
lookup tables recovered from the vendor application (see :mod:`.tables`).
"""

from __future__ import annotations

from .tables import DPI_REG_1_TO_300, DPI_REG_301_TO_320


def dpi_to_index(dpi: int) -> int:
    """Convert a DPI value to the internal stage index.

    Args:
        dpi: Requested DPI. Values outside 50..22000 are clamped.

    Returns:
        The internal index in ``1..320``.
    """
    clamped = max(50, min(22000, int(dpi)))
    if clamped <= 10000:
        return max(1, min(200, round(clamped / 50)))
    return max(201, min(320, round(clamped / 100) + 100))


def index_to_dpi(idx: int) -> int:
    """Convert an internal stage index back to a DPI value.

    Args:
        idx: Internal index. Values outside 1..320 are clamped.

    Returns:
        The DPI value in 50..22000.
    """
    idx = max(1, min(320, int(idx)))
    if idx < 201:
        return idx * 50
    return (idx - 100) * 100


def encode_dpi_index(idx: int) -> tuple[int, int, int]:
    """Encode an internal DPI index into its three wire-format fields.

    Mirrors the encoding performed by the vendor application.

    Args:
        idx: Internal index. Values outside 1..320 are clamped.

    Returns:
        A ``(reg_byte, range_flag, high_bit)`` tuple.
    """
    idx = max(1, min(320, int(idx)))
    if idx <= 300:
        reg_byte = DPI_REG_1_TO_300[idx - 1]
    else:
        reg_byte = DPI_REG_301_TO_320[idx - 301]
    range_flag = 1 if (201 <= idx <= 220 or idx >= 301) else 0
    high_bit = 1 if idx >= 221 else 0
    return reg_byte, range_flag, high_bit


def decode_dpi_bytes(reg_byte: int, range_flag: int, high_bit: int) -> int:
    """Decode the wire-format DPI fields back into a DPI value.

    The closest index whose range flag and high bit match is chosen. An
    all-zero triple means "unset" and decodes to the factory value of 800 DPI.

    Args:
        reg_byte: DPI register byte.
        range_flag: Range flag (1 for indices 201..220 and 301..320).
        high_bit: High bit (1 for indices 221 and above).

    Returns:
        The decoded DPI value.
    """
    if reg_byte == 0 and range_flag == 0 and high_bit == 0:
        return 800
    best_idx = 16
    best_diff = 999
    for idx in range(1, 321):
        rb, rf, hb = encode_dpi_index(idx)
        if hb == high_bit and rf == range_flag:
            diff = abs(rb - reg_byte)
            if diff < best_diff:
                best_diff = diff
                best_idx = idx
                if diff == 0:
                    break
    return index_to_dpi(best_idx)


def checksum16_be(data: bytes | bytearray, start: int = 3) -> tuple[int, int]:
    """Compute the 16-bit big-endian sum checksum used by the mouse.

    Args:
        data: Report buffer.
        start: Index of the first byte included in the sum (the 3-byte header
            of a ``SetFeature`` report is skipped by default).

    Returns:
        A ``(high_byte, low_byte)`` tuple of ``sum(data[start:]) & 0xFFFF``.
    """
    total = sum(data[start:]) & 0xFFFF
    return (total >> 8) & 0xFF, total & 0xFF
