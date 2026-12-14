"""Decoders for reports read back from the mouse (``GetFeature`` / input reports)."""

from __future__ import annotations

from .encoding import checksum16_be, decode_dpi_bytes
from .models import G1Settings, TelemetryEvent
from .tables import BUTTON_ACTIONS, POLLING_RATES_HZ, SOFT_FIRE_KEY


def parse_polling_rate_response(buf: bytes) -> tuple[int, int]:
    """Dekode respons Report 0x06 (9 byte) -> (polling_rate_hz, hs_mode)."""
    if len(buf) < 4:
        raise ValueError(f"Respons polling rate terlalu pendek: {len(buf)} byte")
    code = buf[2]
    code_to_hz = {0x08: 125, 0x04: 250, 0x02: 500, 0x01: 1000}
    if code in code_to_hz:
        return code_to_hz[code], 0
    idx = buf[3] & 0x0F
    hs = (buf[3] >> 4) & 0x0F
    return POLLING_RATES_HZ.get(idx, 1000), hs


def parse_dpi_sensor_response(buf: bytes, cfg: G1Settings | None = None) -> G1Settings:
    """Decode a report 0x04 response (56 bytes) into :class:`G1Settings`."""
    if len(buf) < 48:
        raise ValueError(f"Respons DPI/sensor terlalu pendek: {len(buf)} byte")
    out = cfg or G1Settings()
    p = buf[2:]
    out.lod_mm = 1 if ((p[0] >> 4) & 0x0F) == 0 else 2
    out.ripple_control = bool(p[0] & 0x0F)
    out.angle_snap = bool((p[1] >> 4) & 0x0F)
    out.motion_sync = bool(p[1] & 0x0F)
    enable_mask = p[2]
    high_mask = p[3]
    for i in range(8):
        out.dpi_enabled[i] = bool(enable_mask & (1 << i))
        reg_byte = p[5 + i]
        range_flag = p[13 + i]
        high_bit = 1 if (high_mask & (1 << i)) else 0
        if reg_byte != 0 or range_flag != 0 or high_bit != 0:
            out.dpi_stages[i] = decode_dpi_bytes(reg_byte, range_flag, high_bit)
    out.active_dpi_stage = max(1, min(8, p[21]))
    for i in range(8):
        off = 22 + i * 3
        if off + 2 < len(p):
            out.dpi_colors[i] = (p[off], p[off + 1], p[off + 2])
    return out


def parse_light_response(buf: bytes, cfg: G1Settings | None = None) -> G1Settings:
    """Dekode respons Report 0x05 (15 byte) sesuai FUN_0041f9e0."""
    if len(buf) < 10:
        raise ValueError(f"Respons lighting terlalu pendek: {len(buf)} byte")
    out = cfg or G1Settings()
    p = buf[2:]
    out.light_mode = min(11, (p[0] >> 4) & 0x0F)
    out.light_speed = max(4, min(8, 9 - (p[1] & 0x0F)))
    out.light_brightness = max(1, min(8, p[2] & 0x0F))
    out.sleep_timer_min = max(1, min(60, ((p[2] >> 4) & 0x0F) | (p[1] & 0xF0)))
    out.light_color = (p[3], p[4], p[5])
    out.sleep_time_half_min = max(1, min(60, p[6]))
    out.debounce_ms = max(4, min(50, p[7] * 2))
    return out


_BYTES_TO_BUTTON_ID: dict[tuple[int, int, int], int] = {
    (b0, b1, b2): bid for bid, (_, b0, b1, b2) in BUTTON_ACTIONS.items() if bid not in (16, 17)
}


def parse_button_map_response(buf: bytes, cfg: G1Settings | None = None) -> G1Settings:
    """Decode a report 0x08 response (59 bytes), verifying its 16-bit checksum."""
    if len(buf) < 58 or buf[0] != 0x08:
        raise ValueError("Invalid report 0x08 response")
    hi, lo = checksum16_be(buf[2:56], start=0)
    if (buf[56], buf[57]) != (hi, lo):
        raise ValueError(f"Report 0x08 checksum mismatch: {(buf[56], buf[57])} != {(hi, lo)}")

    out = cfg or G1Settings()
    p = buf[2:]
    buttons: list[int] = []
    for i in range(18):
        b0, b1, b2 = p[i * 3], p[i * 3 + 1], p[i * 3 + 2]
        if b0 == 0x08 and b1 == 0x00:
            buttons.append(10)
            if b2 > 0:
                out.fire_delay_ms = max(10, min(250, b2 * 10))
        elif (b0, b1, b2) in _BYTES_TO_BUTTON_ID:
            buttons.append(_BYTES_TO_BUTTON_ID[(b0, b1, b2)])
        elif b0 == 0x11 and b1 == 0x00 and b2 == SOFT_FIRE_KEY:
            buttons.append(10)
            out.soft_fire = True
        elif b0 == 0x11:
            buttons.append(16)
            out.shortcuts[i] = (b1 & 0x0F, b2)
        elif b0 == 0x12:
            buttons.append(17)
            out.button_macros[i] = b2
        else:
            buttons.append(0)
    out.buttons = buttons
    return out


def parse_telemetry_report(buf: bytes) -> TelemetryEvent | None:
    """Dekode Input Report 0x03 (5 byte: [0x03, 0x77, event_type, lo, hi]) sesuai FUN_0042aef0."""
    if len(buf) >= 5 and buf[0] == 0x03:
        payload = buf[1:5]
    elif len(buf) == 4 and buf[0] == 0x77:
        payload = buf
    else:
        return None

    if payload[0] != 0x77:
        return None

    ev_type = payload[1]
    lo = payload[2]
    hi = payload[3]
    ev = TelemetryEvent()

    if ev_type == 0x10 and 1 <= lo <= 8:
        ev.active_dpi_stage = lo
        return ev
    if ev_type == 0x20 and 1 <= (lo & 0x0F) <= 4:
        ev.polling_rate_hz = POLLING_RATES_HZ.get((lo & 0x0F) - 1, 1000)
        return ev
    if ev_type == 0x70:
        ev.light_mode = min(11, (lo >> 4) & 0x0F)
        return ev
    if ev_type & 0x40:
        if lo == 3:
            ev.charging = True
        elif lo == 2:
            ev.charging = False
            ev.battery_percent = 100
        elif 1 <= hi <= 100:
            ev.charging = False
            ev.battery_percent = hi
        return ev
    return None
