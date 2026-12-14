"""Tests for profile and macro persistence (no hardware needed)."""

from furycube_g1.controller import G1Controller
from furycube_g1.protocol import G1Settings, MacroDef, MacroStep


def test_profile_persistence(tmp_path):
    ctrl = G1Controller(config_dir=tmp_path)
    ctrl.save_profile(
        "Gaming", G1Settings(polling_rate_hz=500, debounce_ms=14, active_dpi_stage=4)
    )
    assert "Gaming" in ctrl.list_profiles()
    loaded = ctrl.load_profile("Gaming")
    assert (loaded.polling_rate_hz, loaded.debounce_ms, loaded.active_dpi_stage) == (500, 14, 4)


def test_default_profile_is_created(tmp_path):
    assert G1Controller(config_dir=tmp_path).list_profiles() == ["Default"]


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
