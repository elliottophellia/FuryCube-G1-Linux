"""Builders for the frames written to the G1 configuration channel.

Every function returns plain bytes (no I/O); the transport layer prefixes the
report id, sends the frame and waits for the matching response. Reads and
writes are chunked to the link's payload limit (``CHUNK_WIRED`` over the cable,
``CHUNK_24G`` over the 2.4 GHz receiver).
"""

from __future__ import annotations

from .encoding import encode_frame
from .tables import (
    HEADER_SIZE,
    MACRO_ENTRY,
    PROFILE_SIZE,
    PROFILE_STRIDE,
    SUBFN,
)

__all__ = [
    "build_begin_frame",
    "build_commit_frame",
    "build_read_block_frames",
    "build_read_header_frame",
    "build_read_led_count_frame",
    "build_read_macro_detail_frames",
    "build_read_macro_table_frames",
    "build_read_profile_frames",
    "build_ready_frame",
    "build_write_header_frame",
    "build_write_macro_frames",
    "build_write_settings_frame",
    "frames_for_region",
]


def build_begin_frame() -> bytes:
    """Start a configuration session (subfn 1)."""
    return encode_frame(SUBFN.BEGIN)


def build_commit_frame() -> bytes:
    """End a configuration session and commit (subfn 2)."""
    return encode_frame(SUBFN.COMMIT)


def build_ready_frame() -> bytes:
    """Probe whether the configuration controller is ready (subfn 0xAA).

    The device answers ``status == 0`` with the first payload byte set to
    ``0xFF`` once it is ready to serve configuration memory.
    """
    return encode_frame(SUBFN.READY)


def build_read_header_frame() -> bytes:
    """Read the 34-byte global header (subfn 3, offset 0)."""
    return encode_frame(SUBFN.READ_HEADER, size=HEADER_SIZE, offset=0)


def build_write_header_frame(header: bytes) -> bytes:
    """Write the 34-byte global header (subfn 4, offset 0)."""
    if len(header) != HEADER_SIZE:
        raise ValueError(f"header must be {HEADER_SIZE} bytes, got {len(header)}")
    return encode_frame(SUBFN.WRITE_HEADER, size=HEADER_SIZE, offset=0, payload=header)


def build_read_led_count_frame() -> bytes:
    """Read the LED count (subfn 5, 1 byte at offset 0); 0 on non-RGB hardware."""
    return encode_frame(SUBFN.READ_REGION, size=1, offset=0)


def build_read_profile_frames(profile: int, chunk: int) -> list[bytes]:
    """Read one 86-byte profile block (subfn 5, offset ``profile << 7``)."""
    if not 0 <= profile <= 7:
        raise ValueError(f"profile out of range: {profile}")
    return frames_for_region(
        SUBFN.READ_REGION,
        PROFILE_SIZE,
        profile * PROFILE_STRIDE,
        chunk,
    )


def build_write_settings_frame(profile: int, settings: bytes, chunk: int) -> list[bytes]:
    """Write the 21-byte settings block of one profile (subfn 6).

    The vendor app writes at offset ``profile << 6``.
    """
    if len(settings) > chunk:
        raise ValueError(f"settings block exceeds chunk size: {len(settings)} > {chunk}")
    if not 0 <= profile <= 7:
        raise ValueError(f"profile out of range: {profile}")
    return [
        encode_frame(
            SUBFN.WRITE_SETTINGS,
            size=len(settings),
            offset=profile * 64,
            payload=settings,
        )
    ]


def build_read_macro_table_frames(chunk: int, count: int) -> list[bytes]:
    """Read the macro slot table (subfn 7): ``count`` triplets from offset 0."""
    return frames_for_region(SUBFN.READ_MACROS, MACRO_ENTRY * count, 0, chunk)


def build_read_macro_detail_frames(chunk: int, count: int) -> list[bytes]:
    """Read one byte of macro detail per slot (subfn 27) from offset 0."""
    return frames_for_region(SUBFN.READ_MACRO_DETAIL, count, 0, chunk)


def build_write_macro_frames(blob: bytes, chunk: int) -> list[bytes]:
    """Write a macro region (subfn 9) in chunks, starting at offset 0."""
    return frames_for_region(SUBFN.WRITE_REGION, len(blob), 0, chunk, payload=blob)


def build_read_block_frames(size: int, offset: int, chunk: int) -> list[bytes]:
    """Read an arbitrary region (subfn 5)."""
    return frames_for_region(SUBFN.READ_REGION, size, offset, chunk)


def frames_for_region(
    subfn: int,
    size: int,
    offset: int,
    chunk: int,
    payload: bytes = b"",
) -> list[bytes]:
    """Split a region transfer into frames of at most ``chunk`` payload bytes.

    Args:
        subfn: Sub-function id (a read or a write).
        size: Total bytes to transfer.
        offset: Byte offset of the region inside the addressed area.
        chunk: Link payload limit (56 wired, 24 over 2.4 GHz).
        payload: Data to send (writes only); reads leave it empty.

    Returns:
        One frame per chunk.
    """
    if size < 0:
        raise ValueError("size must be positive")
    if chunk <= 0:
        raise ValueError("chunk must be positive")
    if not 0 <= offset <= 0xFFFF:
        raise ValueError("offset out of range")
    if payload and len(payload) < size:
        raise ValueError("payload shorter than size")

    frames: list[bytes] = []
    done = 0
    while done < size:
        take = min(chunk, size - done)
        if take + offset > 0xFFFF:
            raise ValueError("region crosses the 16-bit offset space")
        frames.append(
            encode_frame(
                subfn,
                size=take,
                offset=offset + done,
                payload=payload[done : done + take],
            )
        )
        done += take
    return frames
