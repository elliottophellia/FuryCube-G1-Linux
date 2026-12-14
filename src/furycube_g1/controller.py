"""High-level controller: device I/O, profiles and macros for the FuryCube G1."""

from __future__ import annotations

import json
import time
from pathlib import Path

from .hid.device import DeviceInfo, HidDevice, HidError, enumerate_devices, find_config_interface
from .protocol import (
    G1Settings,
    MacroDef,
    TelemetryEvent,
    build_button_map_packet,
    build_dpi_sensor_packet,
    build_light_debounce_packet,
    build_macro_packets,
    build_move_wake_packet,
    build_polling_rate_packet,
    build_query_packet,
    build_sync_packet,
    parse_button_map_response,
    parse_dpi_sensor_response,
    parse_light_response,
    parse_polling_rate_response,
    parse_telemetry_report,
)

DEFAULT_CONFIG_DIR = Path.home() / ".config" / "furycube-g1"


class G1Controller:
    """Reads/writes mouse settings over hidraw and persists profiles and macros as JSON."""

    def __init__(self, config_dir: Path | None = None):
        self.config_dir = config_dir or DEFAULT_CONFIG_DIR
        self.profiles_dir = self.config_dir / "profiles"
        self.macros_path = self.config_dir / "macros.json"
        self.device_info: DeviceInfo | None = None

    def detect(self) -> DeviceInfo | None:
        """Locate the vendor-configuration hidraw node of an attached G1."""
        self.device_info = find_config_interface()
        if self.device_info is None:
            all_g11 = enumerate_devices(only_g11=True)
            if all_g11:
                self.device_info = all_g11[0]
        return self.device_info

    def read_from_device(self, base_cfg: G1Settings | None = None) -> G1Settings:
        """Read the active configuration from the mouse (reports 0x06, 0x04, 0x05 and, when its checksum is valid, 0x08)."""
        info = self.device_info or self.detect()
        if info is None:
            raise HidError("FuryCube G1 not detected (or the udev rule is not installed).")

        cfg = G1Settings.from_dict(base_cfg.to_dict()) if base_cfg is not None else G1Settings()
        with HidDevice(info.path, writable=True) as dev:

            def _query(rid: int, length: int) -> bytes:
                raw = b""
                for _ in range(6):
                    dev.set_feature(build_query_packet(rid, length, 1))
                    time.sleep(0.14)
                    raw = dev.get_feature(rid, length)
                    if raw and raw[0] == rid:
                        return raw
                    time.sleep(0.08)
                raise HidError(
                    f"The mouse did not answer query 0x{rid:02X} (make sure it is awake: "
                    "move it, then try again)."
                )

            cfg.polling_rate_hz, _ = parse_polling_rate_response(_query(0x06, 9))
            parse_dpi_sensor_response(_query(0x04, 0x38), cfg)
            parse_light_response(_query(0x05, 0x0F), cfg)

            # Only trust report 0x08 when the firmware echoes header 0x08 with a valid checksum
            try:
                dev.set_feature(build_query_packet(0x08, 0x3B, 1))
                time.sleep(0.15)
                raw8 = dev.get_feature(0x08, 0x3B)
                if raw8 and raw8[0] == 0x08:
                    parse_button_map_response(raw8, cfg)
            except (HidError, OSError, ValueError):
                pass

        return cfg

    def apply_to_device(self, cfg: G1Settings, include_buttons: bool = True) -> None:
        """Write the configuration to the mouse with SetFeature (300 ms apart for the wireless link)."""
        info = self.device_info or self.detect()
        if info is None:
            raise HidError("FuryCube G1 not detected (or the udev rule is not installed).")

        # Safety guard: at least one button must remain Left Click, or the mouse becomes unusable
        buttons = list(cfg.buttons)
        if 1 not in buttons:
            buttons[0] = 1

        packets = [
            build_sync_packet(),
            build_dpi_sensor_packet(cfg),
            build_light_debounce_packet(cfg),
            build_polling_rate_packet(cfg.polling_rate_hz),
            build_move_wake_packet(cfg.move_wake),
        ]
        if include_buttons:
            packets.append(
                build_button_map_packet(
                    buttons,
                    fire_delay_ms=cfg.fire_delay_ms,
                    shortcuts=cfg.shortcuts,
                    button_macros=cfg.button_macros,
                    soft_fire=cfg.soft_fire,
                )
            )

        with HidDevice(info.path, writable=True) as dev:
            for pkt in packets:
                dev.set_feature(pkt)
                time.sleep(0.3)

    def factory_reset_device(self) -> G1Settings:
        """Restore every register to the vendor factory defaults."""
        factory = G1Settings(soft_fire=False)
        self.apply_to_device(factory, include_buttons=True)
        return factory

    def upload_macro_to_device(self, macro_slot: int, macro: MacroDef) -> None:
        """Upload a macro to an onboard slot (three 64-byte chunks of report 0x09)."""
        info = self.device_info or self.detect()
        if info is None:
            raise HidError("FuryCube G1 not detected.")
        chunks = build_macro_packets(macro_slot, macro)
        with HidDevice(info.path, writable=True) as dev:
            dev.set_feature(build_sync_packet())
            time.sleep(0.25)
            for chunk in chunks:
                dev.set_feature(chunk)
                time.sleep(0.3)

    def poll_telemetry(self) -> list[TelemetryEvent]:
        """Drain queued input report 0x03 (battery, DPI, light hotkey) without blocking."""
        info = self.device_info or self.detect()
        if info is None:
            return []
        events: list[TelemetryEvent] = []
        try:
            with HidDevice(info.path, writable=False) as dev:
                for _ in range(8):
                    raw = dev.read(64)
                    if not raw:
                        break
                    ev = parse_telemetry_report(raw)
                    if ev is not None:
                        events.append(ev)
        except (HidError, OSError):
            return []
        return events

    def list_profiles(self) -> list[str]:
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        names = sorted(p.stem for p in self.profiles_dir.glob("*.json"))
        if not names:
            self.save_profile("Default", G1Settings())
            names = ["Default"]
        return names

    def load_profile(self, name: str) -> G1Settings:
        path = self.profiles_dir / f"{name}.json"
        if not path.is_file():
            return G1Settings()
        data = json.loads(path.read_text(encoding="utf-8"))
        cfg = G1Settings.from_dict(data)
        if data.get("schema_version") != 2:
            self.save_profile(name, cfg)
        return cfg

    def save_profile(self, name: str, cfg: G1Settings) -> Path:
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        path = self.profiles_dir / f"{name}.json"
        path.write_text(json.dumps(cfg.to_dict(), indent=2), encoding="utf-8")
        return path

    def delete_profile(self, name: str) -> None:
        path = self.profiles_dir / f"{name}.json"
        if path.is_file():
            path.unlink()

    def load_macros(self) -> list[MacroDef]:
        if not self.macros_path.is_file():
            return []
        try:
            raw = json.loads(self.macros_path.read_text(encoding="utf-8"))
            return [MacroDef.from_dict(m) for m in raw]
        except (OSError, json.JSONDecodeError):
            return []

    def save_macros(self, macros: list[MacroDef]) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.macros_path.write_text(
            json.dumps([m.to_dict() for m in macros], indent=2),
            encoding="utf-8",
        )
