"""Tests for the pure-Python G1 protocol codec (no hardware needed)."""

import pytest

from furycube_g1.protocol import (
    CHUNK_WIRED,
    HEADER_MAGIC,
    HEADER_SIZE,
    PRODUCT_ID_DONGLE,
    PRODUCT_ID_WIRED,
    PROFILE_SIZE,
    SUBFN,
    VENDOR_ID,
    G1Settings,
    MacroDef,
    MacroStep,
    build_begin_frame,
    build_commit_frame,
    build_read_profile_frames,
    build_ready_frame,
    build_write_header_frame,
    checksum16,
    decode_frame,
    encode_frame,
    frames_for_region,
    parse_global_header,
    parse_profile_block,
    parse_settings_block,
    parse_status_response,
    parse_telemetry_report,
)
from furycube_g1.protocol.tables import STATUS_OK


def response(
    subfn: int, status: int = STATUS_OK, payload: bytes = b"", size: int = 0, offset: int = 0
) -> bytes:
    """Build a device response report (report id included)."""
    frame = bytearray(encode_frame(subfn, size=size, offset=offset, payload=payload))
    total = checksum16(frame[:1] + frame[1:])
    frame[1] = total & 0xFF
    frame[2] = (total >> 8) & 0xFF
    # responses carry their own status byte
    raw = bytes([4]) + bytes(frame)
    raw = bytearray(raw)
    raw[1 + 7] = status
    return bytes(raw)


def header_response(header: bytes) -> bytes:
    return response(SUBFN.READ_HEADER, payload=header, size=HEADER_SIZE)


class TestFrameCodec:
    def test_checksum_covers_payload_section(self):
        frame = encode_frame(SUBFN.READ_HEADER, size=34, offset=0)
        assert checksum16(frame) == frame[1] | (frame[2] << 8)
        assert checksum16(frame) == sum(frame[3:64]) & 0xFFFF

    def test_header_fields(self):
        frame = encode_frame(SUBFN.READY)
        assert frame[0] == 0x04
        assert frame[3] == SUBFN.READY
        assert len(frame) == 63

    def test_rejects_oversize_payload(self):
        with pytest.raises(ValueError):
            encode_frame(SUBFN.READY, payload=b"\x00" * 56)

    def test_decode_roundtrip(self):
        frame = encode_frame(SUBFN.READ_REGION, size=12, offset=0x1234, payload=b"abc")
        out = decode_frame(bytes([4]) + frame)
        assert out["cmd"] == 0x04
        assert out["subfn"] == SUBFN.READ_REGION
        assert out["size"] == 12
        assert out["offset"] == 0x1234
        assert out["payload"][:3] == b"abc"


class TestRegionChunking:
    def test_single_chunk(self):
        frames = frames_for_region(SUBFN.WRITE_REGION, 20, 0x40, CHUNK_WIRED)
        assert len(frames) == 1
        out = decode_frame(bytes([4]) + frames[0])
        assert out["size"] == 20
        assert out["offset"] == 0x40

    def test_splits_at_link_limit(self):
        frames = frames_for_region(SUBFN.READ_REGION, 56, 0, CHUNK_WIRED)
        assert len(frames) == 2
        offsets = [decode_frame(bytes([4]) + f)["offset"] for f in frames]
        assert offsets == [0, 55]

    def test_24g_uses_smaller_chunks(self):
        frames = frames_for_region(SUBFN.READ_REGION, 100, 0, 24)
        assert len(frames) == 5

    def test_payload_must_cover_size(self):
        with pytest.raises(ValueError):
            frames_for_region(SUBFN.WRITE_REGION, 10, 0, 56, payload=b"short")


class TestProtocolFrames:
    def test_session_frames(self):
        begin = decode_frame(bytes([4]) + build_begin_frame())
        commit = decode_frame(bytes([4]) + build_commit_frame())
        ready = decode_frame(bytes([4]) + build_ready_frame())
        assert begin["subfn"] == SUBFN.BEGIN
        assert commit["subfn"] == SUBFN.COMMIT
        assert ready["subfn"] == SUBFN.READY
        assert ready["size"] == 0

    def test_header_frame_carries_payload(self):
        header = bytes([0x9A, 0x55]) + b"\x00" * 5 + bytes([3, 0, 10, 0]) + bytes(23)
        frame = build_write_header_frame(header)
        out = decode_frame(bytes([4]) + frame)
        assert out["subfn"] == SUBFN.WRITE_HEADER
        assert out["size"] == HEADER_SIZE
        assert out["payload"][:2] == b"\x9a\x55"

    def test_header_frame_size_checked(self):
        with pytest.raises(ValueError):
            build_write_header_frame(b"\x00" * 33)


class TestParsers:
    def test_header_parse(self):
        raw = bytearray(HEADER_SIZE)
        raw[0], raw[1] = 0x9A, 0x55  # little-endian magic
        raw[5] = 7  # macro slots
        raw[7] = 10  # valid flag
        raw[9], raw[10] = 0x05, 0x89  # sensor model 0x8905
        raw[12], raw[13] = 0x10, 0x27  # max dpi 10000
        header = parse_global_header(header_response(bytes(raw)))
        assert header.configured
        assert header.magic == HEADER_MAGIC
        assert header.macro_slots == 7
        assert header.sensor_model == 0x8905
        assert header.max_dpi == 10000

    def test_unconfigured_header(self):
        header = parse_global_header(header_response(bytes(HEADER_SIZE)))
        assert not header.configured
        assert header.magic == 0

    def test_status_response_validates_subfn(self):
        from furycube_g1.protocol import ProtocolError

        with pytest.raises(ProtocolError):
            parse_status_response(response(SUBFN.COMMIT), SUBFN.BEGIN)

    def test_status_response_raises_on_device_error(self):
        from furycube_g1.protocol import ProtocolError

        bad = response(SUBFN.READY, status=0xFF)
        with pytest.raises(ProtocolError):
            parse_status_response(bad, SUBFN.READY)

    def test_settings_block(self):
        blob = bytearray(21)
        blob[3] = 1  # 4 - 1 -> 1000 Hz
        blob[0] = 2
        parsed = parse_settings_block(bytes(blob))
        assert parsed["polling_index"] == 3
        assert parsed["profile"] == 2

    def test_profile_block_reassembly(self):
        profiles = build_read_profile_frames(1, CHUNK_WIRED)
        assert len(profiles) == 2  # 86 bytes at 56-byte chunks
        chunks = [
            response(
                SUBFN.READ_REGION,
                payload=bytes(55),
                size=55,
                offset=128 + 55 * k,
            )
            for k in range(2)
        ]
        blob = parse_profile_block(chunks[:1] + chunks[1:])
        assert len(blob) == PROFILE_SIZE

    def test_telemetry_events(self):
        ev = parse_telemetry_report(bytes([0x02, 0x01, 0x10]))
        assert ev is not None and ev.kind == "profile" and ev.index == 1

    def test_telemetry_ignores_other_usages(self):
        assert parse_telemetry_report(bytes([0x02, 0x38, 0x02])) is None


class TestSettingsModel:
    def test_defaults(self):
        cfg = G1Settings()
        assert len(cfg.dpi_stages) == 5
        assert cfg.dpi_stages[0].x == 400
        assert cfg.polling_rate_hz == 1000
        assert cfg.debounce_ms in (6, 8, 12)

    def test_json_roundtrip(self):
        cfg = G1Settings(
            profile=2, active_stage=1, macros=[MacroDef(name="m", steps=[MacroStep(0x04)])]
        )
        clone = G1Settings.from_dict(cfg.to_dict())
        assert clone == cfg

    def test_rejects_six_stages(self):
        from furycube_g1.protocol.models import DpiStage

        with pytest.raises(ValueError):
            G1Settings(dpi_stages=[DpiStage() for _ in range(6)])

    def test_clamps_invalid_enums(self):
        cfg = G1Settings(polling_rate_hz=999, debounce_ms=7, lod_mm=3)
        assert cfg.polling_rate_hz == 1000
        assert cfg.debounce_ms == 6
        assert cfg.lod_mm == 1


class TestDeviceIdentities:
    def test_known_pids(self):
        assert VENDOR_ID == 0x320F
        assert PRODUCT_ID_WIRED == 0x226E
        assert PRODUCT_ID_DONGLE == 0x226F
