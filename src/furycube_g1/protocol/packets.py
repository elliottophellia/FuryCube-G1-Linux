"""Builders for every Feature Report written to the mouse (``SetFeature``).

All builders return ready-to-send ``bytes``. Reports ``0x04``, ``0x05``,
``0x08`` and ``0x09`` carry a 16-bit big-endian sum checksum.
"""

from __future__ import annotations

from .encoding import checksum16_be, dpi_to_index, encode_dpi_index
from .models import G1Settings, MacroDef
from .tables import BUTTON_ACTIONS, POLLING_RATE_CODES, SOFT_FIRE_KEY


def build_sync_packet() -> bytes:
    """Report 0x0C (10 bytes): handshake sent before a configuration write."""
    return bytes([0x0C, 0x0A, 0x01, 0xFE, 0x01, 0xFE, 0x00, 0x00, 0x00, 0x00])


def build_query_packet(report_id: int, length: int, sub: int = 1) -> bytes:
    """Report 0xA0 (8 bytes): ask the firmware to prepare data for GetFeature."""
    return bytes([0xA0, report_id & 0xFF, length & 0xFF, sub & 0xFF, 0x00, 0x00, 0x00, 0x00])


def build_dpi_sensor_packet(cfg: G1Settings) -> bytes:
    """Report 0x04 (56 byte): DPI 8 stage + warna DPI + LOD/Ripple/AngleSnap/MotionSync."""
    buf = bytearray(56)
    buf[0] = 0x04
    buf[1] = 0x38
    buf[2] = 0x01
    lod_nibble = 0 if cfg.lod_mm <= 1 else 1
    buf[3] = (lod_nibble << 4) | (1 if cfg.ripple_control else 0)
    buf[4] = ((1 if cfg.angle_snap else 0) << 4) | (1 if cfg.motion_sync else 0)

    enable_mask = 0
    high_mask = 0
    for i in range(8):
        if cfg.dpi_enabled[i]:
            enable_mask |= 1 << i
        idx = dpi_to_index(cfg.dpi_stages[i])
        reg_byte, range_flag, high_bit = encode_dpi_index(idx)
        if high_bit:
            high_mask |= 1 << i
        buf[8 + i] = reg_byte
        buf[16 + i] = range_flag

    if enable_mask == 0:
        enable_mask = 0x01
    buf[5] = enable_mask
    buf[6] = high_mask
    buf[7] = high_mask
    buf[24] = max(1, min(8, cfg.active_dpi_stage))

    for i in range(8):
        r, g, b = cfg.dpi_colors[i]
        buf[25 + i * 3] = r & 0xFF
        buf[26 + i * 3] = g & 0xFF
        buf[27 + i * 3] = b & 0xFF

    buf[49] = 0x01
    hi, lo = checksum16_be(buf[:50], start=3)
    buf[50] = hi
    buf[51] = lo
    return bytes(buf)


def build_light_debounce_packet(cfg: G1Settings) -> bytes:
    """Report 0x05 (15 byte): 12 mode Lighting, Brightness, Speed, Sleep, Deep Sleep, Debounce.

    Sesuai FUN_0042ba80 (lines 5131-5157) & FUN_0041f9e0:
    - buf[3] = (light_mode & 0x0F) << 4
    - buf[4] = (deep_sleep_min & 0xF0) | ((9 - light_speed) & 0x0F)
    - buf[5] = ((deep_sleep_min & 0x0F) << 4) | (brightness jika mode 1/9, selain itu 8)
    - buf[6..8] = R, G, B
    - buf[9] = sleep_time_half_min (1..60 => 0.5..30.0 menit)
    - buf[10] = debounce_ms // 2 (2..25 => 4..50 ms)
    - buf[11..12] = checksum16_be(buf[3..10])
    """
    buf = bytearray(15)
    buf[0] = 0x05
    buf[1] = 0x0F
    buf[2] = 0x01

    mode = max(0, min(11, cfg.light_mode))
    deep_sleep = max(1, min(60, cfg.sleep_timer_min))
    speed_nibble = (9 - max(4, min(8, cfg.light_speed))) & 0x0F
    bright_nibble = max(1, min(8, cfg.light_brightness)) & 0x0F

    buf[3] = ((mode & 0x0F) << 4) & 0xFF
    buf[4] = ((deep_sleep & 0xF0) | speed_nibble) & 0xFF
    if mode in (1, 9):
        buf[5] = (((deep_sleep & 0x0F) << 4) | bright_nibble) & 0xFF
    else:
        buf[5] = (((deep_sleep & 0x0F) << 4) | 0x08) & 0xFF

    r, g, b = cfg.light_color
    buf[6] = r & 0xFF
    buf[7] = g & 0xFF
    buf[8] = b & 0xFF
    buf[9] = max(1, min(60, cfg.sleep_time_half_min)) & 0xFF
    buf[10] = max(2, min(25, cfg.debounce_ms // 2)) & 0xFF

    hi, lo = checksum16_be(buf[:11], start=3)
    buf[11] = hi
    buf[12] = lo
    return bytes(buf)


def build_polling_rate_packet(rate_hz: int) -> bytes:
    """Report 0x06 (9 byte): Polling rate (125 / 250 / 500 / 1000 Hz)."""
    if rate_hz not in POLLING_RATE_CODES:
        raise ValueError(f"Unsupported polling rate: {rate_hz} (use 125/250/500/1000)")
    code, inv = POLLING_RATE_CODES[rate_hz]
    return bytes([0x06, 0x09, 0x01, code, inv, 0x00, 0x00, 0x00, 0x00])


def build_move_wake_packet(enabled: bool) -> bytes:
    """Report 0x07 (8 byte): Switch Light Effects Hotkey (Press Keys 2+4)."""
    val = 1 if enabled else 0
    return bytes([0x07, 0x08, 0x00, 0xFF, val, (~val) & 0xFF, 0x00, 0x00])


def build_button_map_packet(
    button_ids: list[int],
    fire_delay_ms: int = 20,
    shortcuts: dict[int, tuple[int, int]] | None = None,
    button_macros: dict[int, int] | None = None,
    soft_fire: bool = False,
) -> bytes:
    """Report 0x08 (59 bytes): remap the 18 hardware button slots."""
    buf = bytearray(59)
    buf[0] = 0x08
    buf[1] = 0x3B
    buf[2] = 0x01
    fire_ticks = max(1, min(25, round(fire_delay_ms / 10)))
    sc_map = shortcuts or {}
    mc_map = button_macros or {}

    for i in range(18):
        bid = button_ids[i] if i < len(button_ids) else 0
        _, b0, b1, b2 = BUTTON_ACTIONS.get(bid, BUTTON_ACTIONS[0])
        if bid == 10 and soft_fire:  # Fire = F24, di-repeat oleh daemon software
            b0, b1, b2 = 0x11, 0x00, SOFT_FIRE_KEY
        elif bid == 10:  # Fire Button: [0x08, 0x00, delay_ms // 10]
            b1 = 0x00
            b2 = fire_ticks
        elif bid == 16 and i in sc_map:  # Custom Keyboard Shortcut: [0x11, mod_mask, hid_key]
            mod_mask, hid_key = sc_map[i]
            b0 = 0x11
            b1 = mod_mask & 0x0F
            b2 = hid_key & 0xFF
        elif bid == 17:  # Macro: [0x12, 0x00, macro_slot]
            b0 = 0x12
            b1 = 0x00
            b2 = mc_map.get(i, 0) & 0xFF
        buf[3 + i * 3] = b0
        buf[4 + i * 3] = b1
        buf[5 + i * 3] = b2

    hi, lo = checksum16_be(buf[:57], start=3)
    buf[57] = hi
    buf[58] = lo
    return bytes(buf)


def build_macro_packets(macro_slot: int, macro: MacroDef) -> list[bytes]:
    """Bangun 3 chunk Feature Report 0x09 (masing-masing 64 byte) sesuai FUN_0042c290 & FUN_0042b680."""
    raw = bytearray(0x83)
    raw[0] = 0x09
    raw[1] = 0x83
    raw[2] = macro_slot & 0xFF
    raw[3] = macro.repeat_mode & 0xFF
    raw[7] = max(1, min(255, macro.repeat_count)) & 0xFF

    pos = 0
    event_count = 0
    for step in macro.steps:
        delay = max(1, min(6000, step.delay_ms))
        if delay < 128:
            d_byte = delay | (0x00 if step.pressed else 0x80)
            if pos + 2 > 98:
                break
            raw[29 + pos] = d_byte & 0xFF
            raw[30 + pos] = step.keycode & 0xFF
            pos += 2
            event_count += 1
        else:
            rem = (delay % 100) or 1
            d_byte = rem | (0x00 if step.pressed else 0x80)
            if pos + 4 > 98:
                break
            raw[29 + pos] = d_byte & 0xFF
            raw[30 + pos] = step.keycode & 0xFF
            raw[31 + pos] = (delay // 100) & 0xFF
            raw[32 + pos] = 0x03
            pos += 4
            event_count += 2

    raw[28] = event_count & 0xFF
    hi, lo = checksum16_be(raw[:0x81], start=3)
    raw[0x81] = hi
    raw[0x82] = lo

    # Split the 128-byte payload (raw[3..130]) into three 64-byte feature reports
    payload = raw[3:]  # 128 bytes
    chunks: list[bytes] = []
    for chunk_idx in range(3):
        pkt = bytearray(64)
        pkt[0] = 0x09
        pkt[1] = 0x0C if chunk_idx == 2 else 0x40
        pkt[2] = macro_slot & 0xFF
        pkt[3] = chunk_idx
        part = payload[chunk_idx * 60 : (chunk_idx + 1) * 60]
        pkt[4 : 4 + len(part)] = part
        chunks.append(bytes(pkt))
    return chunks
