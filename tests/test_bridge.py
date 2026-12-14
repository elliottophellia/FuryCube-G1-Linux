"""Unit tests for the Android LAN HTTP bridge (no physical mouse required)."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import pytest

from furycube_g1.bridge import create_bridge_server
from furycube_g1.controller import G1Controller
from furycube_g1.protocol import G1Settings


class FakeController(G1Controller):
    """In-memory fake controller to test bridge routes cleanly."""

    def __init__(self, tmp_path):
        super().__init__(config_dir=tmp_path)
        self.hardware_cfg = G1Settings()
        self.apply_calls = 0

    def detect(self):
        return None

    def read_from_device(self, base_cfg=None):
        return G1Settings.from_dict(self.hardware_cfg.to_dict())

    def apply_to_device(self, cfg, include_buttons=True):
        self.hardware_cfg = G1Settings.from_dict(cfg.to_dict())
        self.apply_calls += 1

    def factory_reset_device(self):
        self.hardware_cfg = G1Settings(soft_fire=False)
        return self.hardware_cfg


@pytest.fixture
def live_bridge(tmp_path):
    ctrl = FakeController(tmp_path)
    server, state = create_bridge_server(host="127.0.0.1", port=0, pin="4321", controller=ctrl)
    state.start_input_helper = False
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}", ctrl
    server.shutdown()
    server.server_close()


def _req(url: str, method: str = "GET", body: dict | None = None, pin: str | None = "4321"):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if pin is not None:
        headers["X-Bridge-Pin"] = pin
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_health_and_pin_enforcement(live_bridge):
    base, _ctrl = live_bridge
    status, health = _req(f"{base}/api/v1/health", pin=None)
    assert status == 200
    assert health["pin_required"] is True

    with pytest.raises(urllib.error.HTTPError) as exc_info:
        _req(f"{base}/api/v1/settings", pin="wrong")
    assert exc_info.value.code == 401


def test_apply_sync_and_reset_roundtrip(live_bridge):
    base, ctrl = live_bridge
    cfg = G1Settings(active_dpi_stage=4, polling_rate_hz=500, light_mode=3, fire_delay_ms=10)
    status, applied = _req(f"{base}/api/v1/apply", method="POST", body={"settings": cfg.to_dict()})
    assert status == 200
    assert applied["ok"] is True
    assert ctrl.apply_calls == 1
    assert ctrl.hardware_cfg.polling_rate_hz == 500
    assert "report_0x08" in applied["packets"]

    status, synced = _req(f"{base}/api/v1/sync", method="POST", body={})
    assert status == 200
    assert synced["settings"]["active_dpi_stage"] == 4
    assert synced["settings"]["fire_delay_ms"] == 10

    status, reset_res = _req(f"{base}/api/v1/reset", method="POST", body={})
    assert status == 200
    assert reset_res["settings"]["polling_rate_hz"] == 1000
