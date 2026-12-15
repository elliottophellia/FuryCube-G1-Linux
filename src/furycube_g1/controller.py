"""High-level controller: device I/O, profiles and macros for the FuryCube G1.

The controller owns the link to the configuration channel: it sends frames,
matches the responses (the device — especially over 2.4 GHz — may drop them),
retries, and exposes the configuration as :class:`G1Settings`.
"""

from __future__ import annotations

import json
import select
import time
from dataclasses import dataclass
from pathlib import Path

from .hid.device import DeviceInfo, HidDevice, HidError, find_config_interface
from .protocol import (
    CHUNK_24G,
    CHUNK_WIRED,
    REPORT_ID,
    SUBFN,
    G1Settings,
    MacroDef,
    ProtocolError,
    TelemetryEvent,
    build_begin_frame,
    build_commit_frame,
    build_read_block_frames,
    build_read_header_frame,
    build_read_macro_table_frames,
    build_read_profile_frames,
    build_ready_frame,
    build_write_header_frame,
    build_write_macro_frames,
    build_write_settings_frame,
    decode_frame,
    parse_global_header,
    parse_macro_table,
    parse_status_response,
    parse_telemetry_report,
)
from .protocol.tables import HEADER_MAGIC, MACRO_ENTRY, MACRO_TABLE_SIZE, STATUS_OK

DEFAULT_CONFIG_DIR = Path.home() / ".config" / "furycube-g1"

#: How long to wait for one response before retrying (the wired link answers
#: within milliseconds; the radio link needs up to two seconds).
RESPONSE_TIMEOUT = 2.0
READ_RETRIES = 4
WRITE_RETRIES = 3


@dataclass
class LinkInfo:
    """What the controller learned about the connection."""

    wired: bool = True
    chunk: int = CHUNK_WIRED
    ready: bool = False
    header_magic: int = 0
    macro_slots: int = 0

    @property
    def configured(self) -> bool:
        return self.header_magic == HEADER_MAGIC


class G1Controller:
    """Reads/writes mouse settings over hidraw and persists profiles and macros as JSON."""

    def __init__(self, config_dir: Path | None = None):
        self.config_dir = config_dir or DEFAULT_CONFIG_DIR
        self.profiles_dir = self.config_dir / "profiles"
        self.macros_path = self.config_dir / "macros.json"
        self.device: HidDevice | None = None
        self.device_info: DeviceInfo | None = None
        self.link = LinkInfo()

    # -- device discovery ------------------------------------------------

    def detect(self) -> DeviceInfo | None:
        """Locate the vendor-configuration hidraw node of an attached G1."""
        info = find_config_interface()
        if info is not None:
            self.device = HidDevice(info.path, writable=True)
            self.device_info = info
            self.link.wired = info.product_id != 0x226F
            self.link.chunk = CHUNK_WIRED if self.link.wired else CHUNK_24G
        return self.device_info

    def close(self) -> None:
        if self.device is not None:
            self.device.close()
            self.device = None

    # -- transport ---------------------------------------------------------

    def _exchange(self, frame: bytes, subfn: int, timeout: float = RESPONSE_TIMEOUT) -> bytes:
        """Send one frame and wait for the response echoing ``subfn``.

        Retries up to :data:`READ_RETRIES` times, mirroring the vendor app's
        packet-loss handling over the 2.4 GHz link.
        """
        if self.device is None:
            raise HidError("no device: call detect() first")
        last_error: Exception | None = None
        for _ in range(READ_RETRIES):
            try:
                self.device.write_report(REPORT_ID, frame)
            except OSError as exc:
                raise HidError(f"{self.device.path}: write failed: {exc.strerror}") from exc
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                ready, _, _ = select.select([self.device], [], [], 0.05)
                if not ready:
                    continue
                try:
                    got = self.device.read(64)
                except BlockingIOError:
                    continue
                if not got:
                    continue
                try:
                    parsed = decode_frame(got)
                except ValueError:
                    continue
                if int(parsed["subfn"]) == subfn:
                    return got
            last_error = TimeoutError(f"no response for subfn {subfn:#04x}")
        raise HidError(str(last_error or "exchange failed"))

    def _status_payload(self, frame: bytes, subfn: int) -> bytes:
        return parse_status_response(self._exchange(frame, subfn), subfn)

    def _read_region(self, size: int, offset: int, subfn: int = SUBFN.READ_REGION) -> bytes:
        blob = bytearray()
        for frame in build_read_block_frames(size, offset, self.link.chunk):
            if subfn != SUBFN.READ_REGION:
                # regions with their own subfn keep the same framing
                from .protocol import encode_frame

                chunk = decode_frame(bytes([REPORT_ID]) + frame)
                frame = encode_frame(subfn, size=int(chunk["size"]), offset=int(chunk["offset"]))
            report = self._exchange(frame, subfn)
            parsed = decode_frame(report)
            take = min(int(parsed["size"]), size - len(blob))
            blob += bytes(parsed["payload"])[:take]
        if len(blob) < size:
            raise ProtocolError(f"region truncated: {len(blob)} of {size}")
        return bytes(blob)

    # -- configuration -----------------------------------------------------

    def probe_ready(self) -> bool:
        """Run the 0xAA readiness handshake (needed on the 2.4 GHz link)."""
        frame = build_ready_frame()
        report = self._exchange(frame, SUBFN.READY)
        parsed = decode_frame(report)
        self.link.ready = int(parsed["status"]) == STATUS_OK and bool(parsed["payload"][0] == 0xFF)
        return self.link.ready

    def begin_session(self) -> None:
        self._status_payload(build_begin_frame(), SUBFN.BEGIN)

    def commit_session(self) -> None:
        self._status_payload(build_commit_frame(), SUBFN.COMMIT)

    def read_header(self) -> dict[str, int | bool | bytes]:
        header = parse_global_header(self._exchange(build_read_header_frame(), SUBFN.READ_HEADER))
        self.link.header_magic = header.magic
        self.link.macro_slots = header.macro_slots
        return {
            "magic": header.magic,
            "macro_slots": header.macro_slots,
            "valid": header.valid,
            "configured": header.configured,
            "sensor_model": header.sensor_model,
            "max_dpi": header.max_dpi,
            "raw": header.raw,
        }

    def write_header(self, header: bytes) -> None:
        self._status_payload(build_write_header_frame(header), SUBFN.WRITE_HEADER)

    def read_profile(self, profile: int) -> bytes:
        """Read one 86-byte profile block."""
        frames = build_read_profile_frames(profile, self.link.chunk)
        blob = bytearray()
        for frame in frames:
            report = self._exchange(frame, SUBFN.READ_REGION)
            parsed = decode_frame(report)
            take = min(int(parsed["size"]), PROFILE_BLOCK - len(blob))
            blob += bytes(parsed["payload"])[:take]
        if len(blob) < PROFILE_BLOCK:
            raise ProtocolError(f"profile truncated: {len(blob)} of {PROFILE_BLOCK}")
        return bytes(blob)

    def write_settings(self, profile: int, settings: bytes) -> None:
        """Write the 21-byte settings block of one profile inside a session."""
        self.begin_session()
        try:
            for frame in build_write_settings_frame(profile, settings, self.link.chunk):
                self._status_payload(frame, SUBFN.WRITE_SETTINGS)
        finally:
            self.commit_session()

    def read_macro_table(self) -> list[tuple[int, int, int]]:
        count = self.link.macro_slots
        frames = build_read_macro_table_frames(self.link.chunk, count)
        reports = [self._exchange(f, SUBFN.READ_MACROS) for f in frames]
        return parse_macro_table(reports, count)

    def upload_macro_to_device(self, slot: int, macro: MacroDef) -> None:
        """Write the macro slot table with one slot filled (sub-function 9)."""
        table = bytearray(MACRO_TABLE_SIZE)
        pos = slot * MACRO_ENTRY
        table[pos] = macro.repeat_mode
        table[pos + 1] = max(1, min(255, macro.repeat_count))
        table[pos + 2] = max(0, min(255, len(macro.steps)))
        self.write_macros(bytes(table))

    def write_macros(self, blob: bytes) -> None:
        self.begin_session()
        try:
            for frame in build_write_macro_frames(blob, self.link.chunk):
                self._status_payload(frame, SUBFN.WRITE_REGION)
        finally:
            self.commit_session()

    def read_led_count(self) -> int:
        from .protocol import parse_led_count

        frame = build_read_block_frames(1, 0, self.link.chunk)[0]
        return parse_led_count(self._exchange(frame, SUBFN.READ_REGION))

    def read_firmware_version(self) -> str:
        """Read the version exposed by the 8-byte feature report (report id 5).

        Works even when the configuration memory is unreachable, which makes
        it the most reliable device probe. The unit returns ``04 55 91 01``,
        which encodes firmware ``5.9.1`` (high nibble per component).
        """
        if self.device is None:
            raise HidError("no device: call detect() first")
        raw = self.device.get_feature(5, 8)
        if len(raw) < 4 or raw[1:4] == b"\x00\x00\x00":
            return "unknown"
        return f"{raw[1] >> 4}.{raw[2] >> 4}.{raw[3]}"

    # -- settings round-trip ----------------------------------------------

    def read_from_device(self, base_cfg: G1Settings | None = None) -> G1Settings:
        """Read the active configuration from the mouse.

        On an unconfigured mouse (no ``0x559A`` magic) the vendor app refuses
        to load; this controller returns the factory defaults instead so the
        UI can still offer an initial setup.
        """
        cfg = base_cfg if base_cfg is not None else G1Settings.default()
        if self.device is None:
            raise HidError("no device: call detect() first")
        try:
            header = self.read_header()
        except HidError:
            return cfg
        if not header["configured"]:
            return cfg

        try:
            blob = self.read_profile(cfg.profile)
        except HidError:
            return cfg
        return settings_from_profile_blob(cfg, blob)

    def apply_to_device(self, cfg: G1Settings) -> None:
        """Write the settings of one profile to the mouse."""
        if self.device is None:
            raise HidError("no device: call detect() first")
        if not self.link.wired:
            self.probe_ready()
        settings = settings_blob(cfg)
        self.write_settings(cfg.profile, settings)

    def factory_reset_device(self) -> G1Settings:
        """Restore the vendor factory defaults and write them to the device."""
        factory = G1Settings.default()
        self.apply_to_device(factory)
        return factory

    def poll_telemetry(self) -> list[TelemetryEvent]:
        """Drain queued input reports without blocking."""
        if self.device is None:
            return []
        events: list[TelemetryEvent] = []
        while True:
            ready, _, _ = select.select([self.device], [], [], 0.0)
            if not ready:
                break
            try:
                report = self.device.read(64)
            except BlockingIOError:
                break
            if not report:
                break
            event = parse_telemetry_report(report)
            if event is not None:
                events.append(event)
        return events

    # -- persistent profiles -----------------------------------------------

    def list_profiles(self) -> list[str]:
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        return sorted(p.stem for p in self.profiles_dir.glob("*.json"))

    def load_profile(self, name: str) -> G1Settings:
        path = self.profiles_dir / f"{name}.json"
        if not path.is_file():
            raise FileNotFoundError(f"profile {name} not found")
        return G1Settings.from_dict(json.loads(path.read_text(encoding="utf-8")))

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
        data = json.loads(self.macros_path.read_text(encoding="utf-8"))
        return [MacroDef.from_dict(d) for d in data.get("macros", [])]

    def save_macros(self, macros: list[MacroDef]) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.macros_path.write_text(
            json.dumps({"macros": [m.to_dict() for m in macros]}, indent=2), encoding="utf-8"
        )


#: One profile block on the wire.
PROFILE_BLOCK = 86


def settings_blob(cfg: G1Settings) -> bytes:
    """Encode :class:`G1Settings` into the 21-byte settings block of subfn 6.

    Byte 3 stores ``4 - polling_index`` exactly like the vendor apply handler;
    the remaining fields keep the vendor byte order.
    """
    polling_index = {hz: i for i, hz in enumerate((125, 250, 500, 1000))}
    index = polling_index.get(cfg.polling_rate_hz, 3)
    blob = bytearray(21)
    blob[0] = cfg.profile
    blob[3] = 4 - index
    blob[4] = cfg.debounce_ms // 2
    blob[5] = 1 if cfg.lod_mm == 2 else 0
    blob[6] = (
        (0x01 if cfg.ripple_control else 0)
        | (0x02 if cfg.linear_calibration else 0)
        | (0x04 if cfg.xy_independent else 0)
    )
    blob[7] = cfg.active_stage
    blob[8] = cfg.sleep_24g_idle_min
    blob[9] = cfg.sleep_24g_deep_min
    blob[10] = cfg.sleep_ble_idle_min
    blob[11] = cfg.sleep_ble_deep_min
    return bytes(blob)


def settings_from_profile_blob(cfg: G1Settings, blob: bytes) -> G1Settings:
    """Merge an 86-byte profile block into the model.

    Only the fields with a known offset are touched; everything else keeps
    the value from ``cfg`` (or the stored profile).
    """
    from .protocol.models import DpiStage

    polling = blob[3]
    rate = {4 - i: hz for i, hz in enumerate((125, 250, 500, 1000))}
    sensor_flags = blob[6]
    dpi_stages: list[DpiStage] = []
    for i, off in enumerate(range(16, 16 + 5 * 2, 2)):
        value = blob[off] | (blob[off + 1] << 8)
        if i < len(cfg.dpi_stages):
            stage = cfg.dpi_stages[i]
            dpi_stages.append(DpiStage(x=value, y=value, enabled=stage.enabled))
        else:
            dpi_stages.append(DpiStage(x=value, y=value))
    if dpi_stages:
        cfg.dpi_stages = dpi_stages
    cfg.polling_rate_hz = rate.get(polling, cfg.polling_rate_hz)
    cfg.ripple_control = bool(sensor_flags & 0x01)
    cfg.linear_calibration = bool(sensor_flags & 0x02)
    cfg.xy_independent = bool(sensor_flags & 0x04)
    return cfg
