"""Data models: the full mouse configuration and macro definitions.

``G1Settings`` is the single source of truth shared by the GUI, the CLI and
the controller. It is JSON-serialisable (``to_dict`` / ``from_dict``) so that
profiles can be stored on disk and migrated between schema versions.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from .tables import (
    DEBOUNCE_MS,
    DEFAULT_ACTIVE_STAGE,
    DEFAULT_DEBOUNCE,
    DEFAULT_DPI_STAGES,
    DEFAULT_KEYS,
    DEFAULT_LOD,
    DEFAULT_POLLING_RATE,
    LOD_MM,
    POLLING_RATES,
    SCHEMA_VERSION,
)


@dataclass
class MacroStep:
    """One macro step: a key press or release followed by a delay."""

    keycode: int  # USB HID usage id (e.g. 0x04 = 'A')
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
    """Onboard macro definition (macro slot table + detail area)."""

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
            name=str(d.get("name", "Macro 1"))[:16],
            repeat_count=max(1, min(255, int(d.get("repeat_count", 1)))),
            repeat_mode=max(1, min(3, int(d.get("repeat_mode", 1)))),
            steps=[MacroStep.from_dict(s) for s in d.get("steps", [])],
        )


@dataclass
class DpiStage:
    """One DPI stage with independent X/Y resolution."""

    x: int = 1600
    y: int = 1600
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {"x": self.x, "y": self.y, "enabled": self.enabled}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> DpiStage:
        return cls(
            x=max(50, min(26000, int(d.get("x", 1600)))),
            y=max(50, min(26000, int(d.get("y", 1600)))),
            enabled=bool(d.get("enabled", True)),
        )


def _clamp_member(value: int, members: Iterable[int], default: int) -> int:
    members = list(members)
    return value if value in members else default


@dataclass
class G1Settings:
    """Full configuration of one G1 profile.

    The fields mirror the vendor UI: five DPI stages with independent X/Y
    resolution, report rate, debounce ("Anti-Shake"), lift-off distance
    ("Silent Altitude"), sensor toggles, four wireless sleep timers and the
    key-assignment/macro tables.
    """

    profile: int = 0
    dpi_stages: list[DpiStage] = field(
        default_factory=lambda: [DpiStage(x=x, y=y) for x, y in DEFAULT_DPI_STAGES]
    )
    active_stage: int = DEFAULT_ACTIVE_STAGE
    polling_rate_hz: int = DEFAULT_POLLING_RATE
    debounce_ms: int = DEFAULT_DEBOUNCE
    lod_mm: int = DEFAULT_LOD
    ripple_control: bool = False
    linear_calibration: bool = False
    xy_independent: bool = False
    sleep_24g_idle_min: int = 3
    sleep_24g_deep_min: int = 10
    sleep_ble_idle_min: int = 3
    sleep_ble_deep_min: int = 10
    keys: dict[int, int] = field(default_factory=lambda: dict(DEFAULT_KEYS))
    macros: list[MacroDef] = field(default_factory=list)

    # -- validation -----------------------------------------------------

    def __post_init__(self) -> None:
        self.profile = max(0, min(7, int(self.profile)))
        if not 1 <= len(self.dpi_stages) <= 5:
            raise ValueError("the G1 keeps between 1 and 5 DPI stages")
        self.active_stage = max(0, min(len(self.dpi_stages) - 1, int(self.active_stage)))
        self.polling_rate_hz = _clamp_member(
            self.polling_rate_hz, POLLING_RATES, DEFAULT_POLLING_RATE
        )
        self.debounce_ms = _clamp_member(self.debounce_ms, DEBOUNCE_MS, DEFAULT_DEBOUNCE)
        self.lod_mm = _clamp_member(self.lod_mm, LOD_MM, DEFAULT_LOD)

    # -- serialisation --------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA_VERSION,
            "profile": self.profile,
            "dpi_stages": [s.to_dict() for s in self.dpi_stages],
            "active_stage": self.active_stage,
            "polling_rate_hz": self.polling_rate_hz,
            "debounce_ms": self.debounce_ms,
            "lod_mm": self.lod_mm,
            "ripple_control": self.ripple_control,
            "linear_calibration": self.linear_calibration,
            "xy_independent": self.xy_independent,
            "sleep_24g_idle_min": self.sleep_24g_idle_min,
            "sleep_24g_deep_min": self.sleep_24g_deep_min,
            "sleep_ble_idle_min": self.sleep_ble_idle_min,
            "sleep_ble_deep_min": self.sleep_ble_deep_min,
            "keys": {str(k): v for k, v in sorted(self.keys.items())},
            "macros": [m.to_dict() for m in self.macros],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> G1Settings:
        stages = [DpiStage.from_dict(s) for s in d.get("dpi_stages", [])]
        if not stages:
            stages = [DpiStage(x=x, y=y) for x, y in DEFAULT_DPI_STAGES]
        keys = {int(k): int(v) for k, v in d.get("keys", {}).items()}
        return cls(
            profile=int(d.get("profile", 0)),
            dpi_stages=stages,
            active_stage=int(d.get("active_stage", DEFAULT_ACTIVE_STAGE)),
            polling_rate_hz=int(d.get("polling_rate_hz", DEFAULT_POLLING_RATE)),
            debounce_ms=int(d.get("debounce_ms", DEFAULT_DEBOUNCE)),
            lod_mm=int(d.get("lod_mm", DEFAULT_LOD)),
            ripple_control=bool(d.get("ripple_control", False)),
            linear_calibration=bool(d.get("linear_calibration", False)),
            xy_independent=bool(d.get("xy_independent", False)),
            sleep_24g_idle_min=int(d.get("sleep_24g_idle_min", 3)),
            sleep_24g_deep_min=int(d.get("sleep_24g_deep_min", 10)),
            sleep_ble_idle_min=int(d.get("sleep_ble_idle_min", 3)),
            sleep_ble_deep_min=int(d.get("sleep_ble_deep_min", 10)),
            keys=keys if keys else dict(DEFAULT_KEYS),
            macros=[MacroDef.from_dict(m) for m in d.get("macros", [])],
        )

    @classmethod
    def default(cls) -> G1Settings:
        """Factory defaults as shipped by the vendor."""
        return cls()


@dataclass
class TelemetryEvent:
    """One notification parsed from an input report.

    The vendor app watches the Consumer Control collection for 16-bit usage
    values: ``0x10xx`` marks a profile/DPI stage change, ``0x11xx`` a
    settings change.
    """

    kind: str = "settings"
    index: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "index": self.index}

    @classmethod
    def from_usage(cls, usage: int) -> TelemetryEvent | None:
        high = (usage >> 8) & 0xFF
        if high == 0x10:
            return cls(kind="profile", index=usage & 0x0F)
        if high == 0x11:
            return cls(kind="settings", index=(usage >> 4) & 0x0F)
        return None
