"""Data models: the full mouse configuration, macros and telemetry events.

``G1Settings`` is the single source of truth shared by the GUI, the CLI and
the controller. It is JSON-serialisable (``to_dict`` / ``from_dict``) so that
profiles can be stored on disk and migrated between schema versions.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from .tables import (
    BUTTON_ACTIONS,
    DEFAULT_BUTTON_IDS,
    DEFAULT_DPI_COLORS,
    DEFAULT_DPI_ENABLED,
    DEFAULT_DPI_VALUES,
    SCHEMA_VERSION,
)


@dataclass
class MacroStep:
    """Satu langkah dalam macro (key press/release + delay ms)."""

    keycode: int  # USB HID usage ID (e.g. 0x04 = 'A')
    pressed: bool = True
    delay_ms: int = 20

    def to_dict(self) -> dict[str, Any]:
        return {"keycode": self.keycode, "pressed": self.pressed, "delay_ms": self.delay_ms}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> MacroStep:
        return cls(
            keycode=int(d.get("keycode", 0x04)) & 0xFF,
            pressed=bool(d.get("pressed", True)),
            delay_ms=max(1, min(6000, int(d.get("delay_ms", 20)))),
        )


@dataclass
class MacroDef:
    """Onboard macro definition (report 0x09)."""

    name: str = "Macro 1"
    repeat_count: int = 1  # 1..255
    repeat_mode: int = 1  # 1=repeat N times, 2=until released, 3=toggle
    steps: list[MacroStep] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "repeat_count": self.repeat_count,
            "repeat_mode": self.repeat_mode,
            "steps": [s.to_dict() for s in self.steps],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> MacroDef:
        return cls(
            name=str(d.get("name", "Macro 1")),
            repeat_count=max(1, min(255, int(d.get("repeat_count", 1)))),
            repeat_mode=max(1, min(3, int(d.get("repeat_mode", 1)))),
            steps=[MacroStep.from_dict(s) for s in d.get("steps", [])],
        )


@dataclass
class TelemetryEvent:
    """Decoded input report 0x03 (5 bytes) from the vendor interface."""

    battery_percent: int | None = None
    charging: bool | None = None
    active_dpi_stage: int | None = None
    polling_rate_hz: int | None = None
    light_mode: int | None = None


@dataclass
class G1Settings:
    """Konfigurasi lengkap FuryCube G1 (100% setara struct profil CMS_2_Page / FUN_0042de80)."""

    dpi_stages: list[int] = field(default_factory=lambda: list(DEFAULT_DPI_VALUES))
    dpi_enabled: list[bool] = field(default_factory=lambda: list(DEFAULT_DPI_ENABLED))
    dpi_colors: list[tuple[int, int, int]] = field(default_factory=lambda: list(DEFAULT_DPI_COLORS))
    active_dpi_stage: int = 2  # Factory default = Stage 2 (1600 DPI)
    polling_rate_hz: int = 1000  # 125, 250, 500, 1000
    lod_mm: int = 1  # 1 or 2 mm
    angle_snap: bool = False
    ripple_control: bool = True
    motion_sync: bool = True
    move_wake: bool = True  # Report 0x07: Switch Light Effects (Press Keys 2+4)
    debounce_ms: int = 8  # 4..50 ms (disimpan debounce_ms // 2 = 2..25)
    light_mode: int = 7  # 0..11 (Factory default = 7: Rainbow Wave)
    light_color: tuple[int, int, int] = (0, 255, 0)
    light_brightness: int = 8  # 1..8
    light_speed: int = 6  # 4..8
    sleep_time_half_min: int = 2  # 1..60 => 0.5..30.0 menit (Factory default = 2 => 1.0 menit)
    sleep_timer_min: int = 10  # Deep sleep 1..60 menit (Factory default = 10 menit)
    buttons: list[int] = field(default_factory=lambda: list(DEFAULT_BUTTON_IDS))
    fire_delay_ms: int = 20  # 10..250 ms, multiples of 10 (Fire button)
    scroll_multiplier: int = 1  # 1..10 (software, g11/scroll.py)
    soft_fire: bool = True  # Fire = F24 -> software auto-click (the firmware only sends one click)
    shortcuts: dict[int, tuple[int, int]] = field(
        default_factory=dict
    )  # slot -> (mod_mask, hid_key)
    button_macros: dict[int, int] = field(default_factory=dict)  # slot -> macro_slot (0..7)

    @property
    def light_off_min(self) -> int:
        """Legacy alias of ``sleep_time_half_min``."""
        return self.sleep_time_half_min

    @light_off_min.setter
    def light_off_min(self, val: int) -> None:
        self.sleep_time_half_min = max(1, min(60, int(val)))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "dpi_stages": list(self.dpi_stages),
            "dpi_enabled": list(self.dpi_enabled),
            "dpi_colors": [list(c) for c in self.dpi_colors],
            "active_dpi_stage": self.active_dpi_stage,
            "polling_rate_hz": self.polling_rate_hz,
            "lod_mm": self.lod_mm,
            "angle_snap": self.angle_snap,
            "ripple_control": self.ripple_control,
            "motion_sync": self.motion_sync,
            "move_wake": self.move_wake,
            "debounce_ms": self.debounce_ms,
            "light_mode": self.light_mode,
            "light_color": list(self.light_color),
            "light_brightness": self.light_brightness,
            "light_speed": self.light_speed,
            "sleep_time_half_min": self.sleep_time_half_min,
            "sleep_timer_min": self.sleep_timer_min,
            "buttons": list(self.buttons),
            "fire_delay_ms": self.fire_delay_ms,
            "scroll_multiplier": self.scroll_multiplier,
            "soft_fire": self.soft_fire,
            "shortcuts": {str(k): list(v) for k, v in self.shortcuts.items()},
            "button_macros": {str(k): int(v) for k, v in self.button_macros.items()},
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> G1Settings:
        def _pad(seq: Iterable, length: int, default):
            out = list(seq)[:length]
            while len(out) < length:
                out.append(default)
            return out

        colors = _pad(
            [tuple(c) for c in data.get("dpi_colors", DEFAULT_DPI_COLORS)], 8, (255, 255, 255)
        )
        schema_ver = int(data.get("schema_version", 1))
        raw_buttons = _pad([int(b) for b in data.get("buttons", DEFAULT_BUTTON_IDS)], 18, 0)
        # Auto-migrate schema v1 profiles (where 52 meant Disabled and 0 meant Left Click)
        if (
            schema_ver < SCHEMA_VERSION
            or 52 in raw_buttons
            or 1 not in raw_buttons
            or raw_buttons[16] == 0
        ):
            buttons = list(DEFAULT_BUTTON_IDS)
        else:
            buttons = [b if b in BUTTON_ACTIONS else 0 for b in raw_buttons]

        enabled = _pad([bool(x) for x in data.get("dpi_enabled", DEFAULT_DPI_ENABLED)], 8, False)
        if not any(enabled):
            enabled[0] = True

        shortcuts = {
            int(k): (int(v[0]) & 0x0F, int(v[1]) & 0xFF)
            for k, v in data.get("shortcuts", {}).items()
            if isinstance(v, (list, tuple)) and len(v) >= 2
        }
        button_macros = {int(k): int(v) & 0xFF for k, v in data.get("button_macros", {}).items()}
        sleep_half = int(data.get("sleep_time_half_min", data.get("light_off_min", 2)))

        return cls(
            dpi_stages=_pad(data.get("dpi_stages", DEFAULT_DPI_VALUES), 8, 800),
            dpi_enabled=enabled,
            dpi_colors=colors,
            active_dpi_stage=max(1, min(8, int(data.get("active_dpi_stage", 2)))),
            polling_rate_hz=int(data.get("polling_rate_hz", 1000)),
            lod_mm=1 if int(data.get("lod_mm", 1)) <= 1 else 2,
            angle_snap=bool(data.get("angle_snap", False)),
            ripple_control=bool(data.get("ripple_control", True)),
            motion_sync=bool(data.get("motion_sync", True)),
            move_wake=bool(data.get("move_wake", True)),
            debounce_ms=max(4, min(50, int(data.get("debounce_ms", 8)))),
            light_mode=max(0, min(11, int(data.get("light_mode", 7)))),
            light_color=tuple(data.get("light_color", (0, 255, 0)))[:3],  # type: ignore[arg-type]
            light_brightness=max(1, min(8, int(data.get("light_brightness", 8)))),
            light_speed=max(4, min(8, int(data.get("light_speed", 6)))),
            sleep_time_half_min=max(1, min(60, sleep_half)),
            sleep_timer_min=max(1, min(60, int(data.get("sleep_timer_min", 10)))),
            buttons=buttons,
            fire_delay_ms=max(10, min(250, int(data.get("fire_delay_ms", 20)))),
            scroll_multiplier=max(1, min(10, int(data.get("scroll_multiplier", 1)))),
            soft_fire=bool(data.get("soft_fire", True)),
            shortcuts=shortcuts,
            button_macros=button_macros,
        )
