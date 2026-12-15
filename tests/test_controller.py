"""Tests for profile and macro persistence (no hardware needed)."""

import pytest

from furycube_g1.controller import G1Controller, settings_blob
from furycube_g1.protocol import G1Settings, MacroDef, MacroStep


def test_profile_persistence(tmp_path):
    ctrl = G1Controller(config_dir=tmp_path)
    ctrl.save_profile("Gaming", G1Settings(polling_rate_hz=500, debounce_ms=12, active_stage=3))
    assert "Gaming" in ctrl.list_profiles()
    loaded = ctrl.load_profile("Gaming")
    assert (loaded.polling_rate_hz, loaded.debounce_ms, loaded.active_stage) == (500, 12, 3)


def test_empty_profile_dir_lists_nothing(tmp_path):
    assert G1Controller(config_dir=tmp_path).list_profiles() == []


def test_delete_profile(tmp_path):
    ctrl = G1Controller(config_dir=tmp_path)
    ctrl.save_profile("Temp", G1Settings())
    ctrl.delete_profile("Temp")
    assert "Temp" not in ctrl.list_profiles()


def test_macro_persistence(tmp_path):
    ctrl = G1Controller(config_dir=tmp_path)
    ctrl.save_macros([MacroDef(name="Hello", steps=[MacroStep(0x0B, True, 25)])])
    macros = ctrl.load_macros()
    assert macros[0].name == "Hello" and macros[0].steps[0].keycode == 0x0B


def test_settings_blob_polling_encoding():
    # subfn 6 stores 4 - polling index; 1000 Hz is index 3 -> raw 1
    blob = settings_blob(G1Settings(polling_rate_hz=1000))
    assert blob[3] == 1
    blob = settings_blob(G1Settings(polling_rate_hz=125))
    assert blob[3] == 4
    assert len(blob) == 21


def test_settings_blob_sensor_flags():
    blob = settings_blob(
        G1Settings(ripple_control=True, linear_calibration=True, xy_independent=True)
    )
    assert blob[6] == 0x07


def test_controller_requires_detect_for_io(tmp_path):
    from furycube_g1.hid.device import HidError

    ctrl = G1Controller(config_dir=tmp_path)
    with pytest.raises(HidError):
        ctrl.apply_to_device(G1Settings.default())
