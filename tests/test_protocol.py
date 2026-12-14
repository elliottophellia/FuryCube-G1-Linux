"""Tests for the pure-Python G11 protocol codec (no hardware needed)."""

import pytest

from furycube_g1.protocol import (
    BUTTON_ACTIONS,
    DEFAULT_BUTTON_IDS,
    G1Settings,
    MacroDef,
    MacroStep,
    build_button_map_packet,
    build_dpi_sensor_packet,
    build_light_debounce_packet,
    build_macro_packets,
    build_move_wake_packet,
    build_polling_rate_packet,
    build_query_packet,
    build_sync_packet,
    checksum16_be,
    decode_dpi_bytes,
    dpi_to_index,
    encode_dpi_index,
    index_to_dpi,
    parse_button_map_response,
    parse_dpi_sensor_response,
    parse_light_response,
    parse_polling_rate_response,
    parse_telemetry_report,
)


def get_feature_view(pkt: bytes) -> bytes:
    """Turn a SetFeature packet into what GetFeature returns (2-byte header)."""
    return bytes([pkt[0], pkt[1]]) + pkt[3:]


class TestDpiEncoding:
    def test_index_conversion(self):
        assert dpi_to_index(50) == 1
        assert dpi_to_index(800) == 16
        assert dpi_to_index(10000) == 200
        assert dpi_to_index(10100) == 201
        assert dpi_to_index(22000) == 320

    @pytest.mark.parametrize("dpi", [50, 400, 800, 1600, 3200, 10000, 12000, 22000])
    def test_roundtrip(self, dpi):
        idx = dpi_to_index(dpi)
        assert index_to_dpi(idx) == dpi
        assert decode_dpi_bytes(*encode_dpi_index(idx)) == dpi


class TestPackets:
    def test_sync_and_query(self):
        assert build_sync_packet() == bytes([0x0C, 0x0A, 0x01, 0xFE, 0x01, 0xFE, 0, 0, 0, 0])
        assert build_query_packet(0x04, 0x38, 1) == bytes([0xA0, 0x04, 0x38, 0x01, 0, 0, 0, 0])

    def test_dpi_sensor_roundtrip(self):
        cfg = G1Settings(
            dpi_stages=[400, 800, 1600, 3200, 6400, 12000, 16000, 22000],
            active_dpi_stage=3,
            lod_mm=2,
            angle_snap=True,
            ripple_control=True,
            motion_sync=True,
        )
        pkt = build_dpi_sensor_packet(cfg)
        assert len(pkt) == 56
        assert pkt[:3] == b"\x04\x38\x01"
        assert pkt[3] == 0x11 and pkt[4] == 0x11
        assert (pkt[50], pkt[51]) == checksum16_be(pkt[:50], start=3)
        parsed = parse_dpi_sensor_response(get_feature_view(pkt))
        assert parsed.lod_mm == 2
        assert parsed.angle_snap and parsed.ripple_control and parsed.motion_sync
        assert parsed.active_dpi_stage == 3
        assert parsed.dpi_stages == cfg.dpi_stages

    def test_light_roundtrip(self):
        cfg = G1Settings(
            light_mode=1,
            light_color=(10, 20, 30),
            light_brightness=7,
            light_speed=5,
            debounce_ms=12,
            sleep_timer_min=10,
            sleep_time_half_min=4,
        )
        pkt = build_light_debounce_packet(cfg)
        assert len(pkt) == 15 and pkt[:3] == b"\x05\x0f\x01"
        assert (pkt[11], pkt[12]) == checksum16_be(pkt[:11], start=3)
        parsed = parse_light_response(get_feature_view(pkt))
        assert (parsed.light_mode, parsed.light_color) == (1, (10, 20, 30))
        assert (parsed.light_brightness, parsed.light_speed) == (7, 5)
        assert (parsed.debounce_ms, parsed.sleep_time_half_min, parsed.sleep_timer_min) == (
            12,
            4,
            10,
        )

    def test_factory_light_capture_decodes(self):
        # Captured from a real G11: Rainbow Wave, 1 min dim timer, 10 min deep sleep.
        resp = bytes.fromhex("050f70 03 a8 c0 c9 f9 3c 04 03 dd 00 00 00".replace(" ", ""))
        parsed = parse_light_response(resp)
        assert parsed.light_mode == 7

    def test_polling_rate_and_move_wake(self):
        assert build_polling_rate_packet(1000) == bytes([0x06, 0x09, 0x01, 0x01, 0xFE, 0, 0, 0, 0])
        assert build_polling_rate_packet(125) == bytes([0x06, 0x09, 0x01, 0x08, 0xF7, 0, 0, 0, 0])
        assert parse_polling_rate_response(bytes([0x06, 0x09, 0x01, 0xFE])) == (1000, 0)
        assert build_move_wake_packet(True) == bytes([0x07, 0x08, 0x00, 0xFF, 0x01, 0xFE, 0, 0])
        with pytest.raises(ValueError):
            build_polling_rate_packet(333)


class TestButtonMap:
    def test_factory_table(self):
        pkt = build_button_map_packet(DEFAULT_BUTTON_IDS, fire_delay_ms=20)
        assert len(pkt) == 59 and pkt[:3] == b"\x08\x3b\x01"
        assert pkt[3:6] == b"\x02\x00\x00"  # slot 0  Left Click
        assert pkt[6:9] == b"\x03\x00\x00"  # slot 1  Right Click
        assert pkt[15:18] == b"\x08\x00\x02"  # slot 4  Fire, 20 ms
        assert pkt[51:54] == b"\x09\x00\x00"  # slot 16 Scroll Up
        assert pkt[54:57] == b"\x0a\x00\x00"  # slot 17 Scroll Down
        assert (pkt[57], pkt[58]) == (0x00, 0x47)
        assert parse_button_map_response(get_feature_view(pkt)).buttons == DEFAULT_BUTTON_IDS

    def test_disabled_is_not_left_click(self):
        # Regression: id 0 encodes to 0x01 (Disabled); Left Click is id 1 -> 0x02.
        assert BUTTON_ACTIONS[0][1] == 0x01
        assert BUTTON_ACTIONS[1][1] == 0x02

    def test_fire_delay_shortcut_and_macro(self):
        ids = [1, 2, 3, 6, 10, 0, 5, 4, 0, 0, 0, 0, 0, 0, 0, 0, 16, 17]
        pkt = build_button_map_packet(ids, 10, shortcuts={16: (0x01, 0x0B)}, button_macros={17: 3})
        assert pkt[15:18] == b"\x08\x00\x01"
        assert pkt[51:54] == b"\x11\x01\x0b"
        assert pkt[54:57] == b"\x12\x00\x03"
        parsed = parse_button_map_response(get_feature_view(pkt))
        assert parsed.fire_delay_ms == 10
        assert parsed.shortcuts[16] == (1, 0x0B)
        assert parsed.button_macros[17] == 3

    def test_soft_fire_uses_f24(self):
        pkt = build_button_map_packet(DEFAULT_BUTTON_IDS, 20, soft_fire=True)
        assert pkt[15:18] == b"\x11\x00\x73"
        assert parse_button_map_response(get_feature_view(pkt)).soft_fire

    def test_bad_checksum_rejected(self):
        pkt = bytearray(build_button_map_packet(DEFAULT_BUTTON_IDS))
        pkt[58] ^= 0xFF
        with pytest.raises(ValueError):
            parse_button_map_response(get_feature_view(bytes(pkt)))

    def test_echo_of_query_rejected(self):
        # An idle mouse echoes the 0xA0 query instead of data; it must not be parsed as buttons.
        with pytest.raises(ValueError):
            parse_button_map_response(bytes([0xA0, 0x08]) + bytes(57))


class TestMacroAndTelemetry:
    def test_macro_chunks(self):
        macro = MacroDef(steps=[MacroStep(4, True, 20), MacroStep(4, False, 300)])
        chunks = build_macro_packets(1, macro)
        assert len(chunks) == 3
        assert all(len(c) == 64 and c[0] == 0x09 and c[2] == 1 for c in chunks)
        assert [c[3] for c in chunks] == [0, 1, 2]

    def test_telemetry_dpi_stage(self):
        assert parse_telemetry_report(bytes([3, 0x77, 0x10, 4, 0])).active_dpi_stage == 4

    def test_telemetry_ignores_noise(self):
        assert parse_telemetry_report(b"\x01\x02") is None


class TestSettings:
    def test_dict_roundtrip(self):
        cfg = G1Settings(scroll_multiplier=5, fire_delay_ms=10, polling_rate_hz=500)
        back = G1Settings.from_dict(cfg.to_dict())
        assert back.to_dict() == cfg.to_dict()

    def test_v1_profile_is_migrated(self):
        cfg = G1Settings.from_dict({"buttons": [0, 52, 2, 3, 4, 5, 6, 7]})
        assert cfg.buttons == DEFAULT_BUTTON_IDS

    def test_always_one_stage_enabled(self):
        cfg = G1Settings.from_dict({"dpi_enabled": [False] * 8})
        assert any(cfg.dpi_enabled)
