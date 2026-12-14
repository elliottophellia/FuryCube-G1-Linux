"""HTTP/JSON + UDP discovery bridge so the Android app can configure the mouse over LAN/emulator.

Run via CLI::

    furycube-g1 serve --host 0.0.0.0 --port 8765
    furycube-g1 serve --pin 1234
"""

from __future__ import annotations

import json
import socket
import threading
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from . import __version__
from .controller import G1Controller
from .hid.device import HidError
from .input_daemon import start_daemon
from .protocol import (
    G1Settings,
    MacroDef,
    build_button_map_packet,
    build_dpi_sensor_packet,
    build_light_debounce_packet,
)

DEFAULT_BRIDGE_PORT = 8765
DEFAULT_DISCOVERY_PORT = 8766
DISCOVERY_MAGIC = b"FURYCUBE_G1_DISCOVER_V1"


@dataclass
class BridgeState:
    """Thread-safe shared state exposed by the HTTP server."""

    controller: G1Controller = field(default_factory=G1Controller)
    pin: str | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)
    battery_percent: int | None = None
    charging: bool = False
    active_profile: str = "Default"
    start_input_helper: bool = True

    def health_payload(self) -> dict[str, Any]:
        with self.lock:
            info = self.controller.detect()
            return {
                "service": "furycube-g1-bridge",
                "version": __version__,
                "connected": info is not None,
                "device": (
                    {
                        "name": info.name,
                        "path": info.path,
                        "vendor_id": f"{info.vendor_id:04x}",
                        "product_id": f"{info.product_id:04x}",
                        "bus": info.bus,
                    }
                    if info is not None
                    else None
                ),
                "battery_percent": self.battery_percent,
                "charging": self.charging,
                "pin_required": bool(self.pin),
                "active_profile": self.active_profile,
            }

    def telemetry_payload(self) -> dict[str, Any]:
        with self.lock:
            cfg = self.controller.load_profile(self.active_profile)
            events = self.controller.poll_telemetry()
            changed = False
            for ev in events:
                if ev.charging is not None:
                    self.charging = ev.charging
                if ev.battery_percent is not None:
                    self.battery_percent = ev.battery_percent
                if ev.active_dpi_stage is not None and ev.active_dpi_stage != cfg.active_dpi_stage:
                    cfg.active_dpi_stage = ev.active_dpi_stage
                    changed = True
                if ev.polling_rate_hz is not None and ev.polling_rate_hz != cfg.polling_rate_hz:
                    cfg.polling_rate_hz = ev.polling_rate_hz
                    changed = True
                if ev.light_mode is not None and ev.light_mode != cfg.light_mode:
                    cfg.light_mode = ev.light_mode
                    changed = True
            if changed:
                self.controller.save_profile(self.active_profile, cfg)
            return {
                "battery_percent": self.battery_percent,
                "charging": self.charging,
                "active_dpi_stage": cfg.active_dpi_stage,
                "polling_rate_hz": cfg.polling_rate_hz,
                "light_mode": cfg.light_mode,
                "events": len(events),
            }


def _packet_preview(cfg: G1Settings) -> dict[str, str]:
    """Return hex strings of the primary outgoing packets for diagnostics."""
    return {
        "report_0x04": build_dpi_sensor_packet(cfg).hex(" "),
        "report_0x05": build_light_debounce_packet(cfg).hex(" "),
        "report_0x08": build_button_map_packet(
            cfg.buttons,
            fire_delay_ms=cfg.fire_delay_ms,
            shortcuts=cfg.shortcuts,
            button_macros=cfg.button_macros,
            soft_fire=cfg.soft_fire,
        ).hex(" "),
    }


def make_handler(state: BridgeState) -> type[BaseHTTPRequestHandler]:
    """Create a request handler class bound to *state*."""

    class BridgeHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # Keep CLI output clean unless verbose logging is added.

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1_048_576:
                return {}
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def _authorized(self) -> bool:
            if not state.pin:
                return True
            supplied = self.headers.get("X-Bridge-Pin", "").strip()
            if supplied == state.pin:
                return True
            self._send_json(
                HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Invalid or missing X-Bridge-Pin."}
            )
            return False

        def do_OPTIONS(self) -> None:  # noqa: N802
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Bridge-Pin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/api/v1/health":
                self._send_json(HTTPStatus.OK, state.health_payload())
                return
            if not self._authorized():
                return
            if path == "/api/v1/settings":
                with state.lock:
                    cfg = state.controller.load_profile(state.active_profile)
                    profiles = state.controller.list_profiles()
                    macros = [m.to_dict() for m in state.controller.load_macros()]
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "active_profile": state.active_profile,
                        "profiles": profiles,
                        "settings": cfg.to_dict(),
                        "macros": macros,
                        "packets": _packet_preview(cfg),
                    },
                )
                return
            if path == "/api/v1/telemetry":
                self._send_json(HTTPStatus.OK, {"ok": True, **state.telemetry_payload()})
                return
            self._send_json(
                HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Unknown endpoint: {path}"}
            )

        def do_POST(self) -> None:  # noqa: N802
            if not self._authorized():
                return
            path = urlparse(self.path).path
            try:
                if path == "/api/v1/sync":
                    with state.lock:
                        base = state.controller.load_profile(state.active_profile)
                        cfg = state.controller.read_from_device(base)
                        state.controller.save_profile(state.active_profile, cfg)
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "settings": cfg.to_dict(),
                            "packets": _packet_preview(cfg),
                        },
                    )
                    return

                if path == "/api/v1/apply":
                    body = self._read_json()
                    profile_name = (
                        str(body.get("profile") or state.active_profile).strip() or "Default"
                    )
                    cfg = G1Settings.from_dict(body.get("settings", body))
                    include_buttons = bool(body.get("include_buttons", True))
                    with state.lock:
                        state.active_profile = profile_name
                        state.controller.apply_to_device(cfg, include_buttons=include_buttons)
                        state.controller.save_profile(profile_name, cfg)
                        if state.start_input_helper:
                            start_daemon(
                                cfg.scroll_multiplier, cfg.fire_delay_ms if cfg.soft_fire else 0
                            )
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "active_profile": state.active_profile,
                            "settings": cfg.to_dict(),
                            "packets": _packet_preview(cfg),
                        },
                    )
                    return

                if path == "/api/v1/reset":
                    with state.lock:
                        cfg = state.controller.factory_reset_device()
                        state.controller.save_profile(state.active_profile, cfg)
                    self._send_json(
                        HTTPStatus.OK,
                        {"ok": True, "settings": cfg.to_dict(), "packets": _packet_preview(cfg)},
                    )
                    return

                if path.startswith("/api/v1/macro/"):
                    slot_str = path.rsplit("/", 1)[-1]
                    slot = max(0, min(7, int(slot_str)))
                    body = self._read_json()
                    macro = MacroDef.from_dict(body)
                    with state.lock:
                        state.controller.upload_macro_to_device(slot, macro)
                        macros = state.controller.load_macros()
                        while len(macros) < 8:
                            macros.append(MacroDef(name=f"Macro {len(macros) + 1}"))
                        macros[slot] = macro
                        state.controller.save_macros(macros)
                    self._send_json(
                        HTTPStatus.OK, {"ok": True, "slot": slot, "macro": macro.to_dict()}
                    )
                    return

                if path == "/api/v1/profile/select":
                    body = self._read_json()
                    name = str(body.get("name", "Default")).strip() or "Default"
                    with state.lock:
                        state.active_profile = name
                        cfg = state.controller.load_profile(name)
                    self._send_json(
                        HTTPStatus.OK,
                        {"ok": True, "active_profile": name, "settings": cfg.to_dict()},
                    )
                    return

                self._send_json(
                    HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Unknown endpoint: {path}"}
                )
            except (HidError, OSError, ValueError, json.JSONDecodeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})

    return BridgeHandler


def _discovery_loop(
    state: BridgeState,
    http_port: int,
    disc_port: int,
    stop_event: threading.Event,
) -> None:
    """Respond to UDP LAN discovery broadcasts from the Android companion app."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.settimeout(0.5)
    try:
        sock.bind(("0.0.0.0", disc_port))
    except OSError:
        sock.close()
        return

    hostname = socket.gethostname()
    try:
        while not stop_event.is_set():
            try:
                data, addr = sock.recvfrom(256)
            except TimeoutError:
                continue
            except OSError:
                break
            if DISCOVERY_MAGIC in data:
                health = state.health_payload()
                reply = json.dumps(
                    {
                        "service": "furycube-g1-bridge",
                        "hostname": hostname,
                        "port": http_port,
                        "connected": health["connected"],
                        "device": health["device"]["name"] if health["device"] else None,
                        "pin_required": health["pin_required"],
                    }
                ).encode("utf-8")
                sock.sendto(reply, addr)
    finally:
        sock.close()


def create_bridge_server(
    host: str = "0.0.0.0",
    port: int = DEFAULT_BRIDGE_PORT,
    pin: str | None = None,
    controller: G1Controller | None = None,
) -> tuple[ThreadingHTTPServer, BridgeState]:
    """Instantiate the HTTP server and its shared state (useful in tests)."""
    state = BridgeState(controller=controller or G1Controller(), pin=pin)
    server = ThreadingHTTPServer((host, port), make_handler(state))
    return server, state


def serve_forever(
    host: str = "0.0.0.0",
    port: int = DEFAULT_BRIDGE_PORT,
    discovery_port: int = DEFAULT_DISCOVERY_PORT,
    pin: str | None = None,
) -> int:
    """Start the HTTP bridge and UDP discovery responder until interrupted."""
    server, state = create_bridge_server(host=host, port=port, pin=pin)
    stop_event = threading.Event()
    disc_thread = threading.Thread(
        target=_discovery_loop,
        args=(state, port, discovery_port, stop_event),
        daemon=True,
    )
    disc_thread.start()

    health = state.health_payload()
    dev_desc = (
        f"{health['device']['name']} ({health['device']['vendor_id']}:{health['device']['product_id']})"
        if health["device"]
        else "not detected (waiting for dongle)"
    )
    print(f"FuryCube G1 Android Bridge v{__version__}")
    print(f"  HTTP API  : http://{host}:{port}")
    print(f"  Discovery : UDP port {discovery_port}")
    print(f"  Mouse     : {dev_desc}")
    print(f"  PIN auth  : {'enabled' if pin else 'disabled (open on local network)'}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBridge stopped.")
    finally:
        stop_event.set()
        server.shutdown()
        server.server_close()
    return 0
