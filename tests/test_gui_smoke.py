"""Headless smoke test of the GUI (skipped when PyQt6 is not installed)."""

import os

import pytest

pytest.importorskip("PyQt6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def app():
    from PyQt6.QtWidgets import QApplication

    from furycube_g1.gui.theme import PRO_STYLESHEET

    qapp = QApplication.instance() or QApplication([])
    qapp.setStyleSheet(PRO_STYLESHEET)
    return qapp


def test_window_builds_and_tracks_changes(app, tmp_path):
    from furycube_g1.controller import G1Controller
    from furycube_g1.gui import FuryCubeHubWindow

    win = FuryCubeHubWindow(G1Controller(config_dir=tmp_path), auto_sync=False)
    for page in range(win.pages.count()):
        win.pages.setCurrentIndex(page)
    win.dpi_rows[1][2].setValue(3200)
    assert win.settings.dpi_stages[1].x == 3200
    assert "Unsaved" in win.dirty_lbl.text()


def test_left_click_guard_keeps_one_left_click(app, tmp_path, monkeypatch):
    from furycube_g1.controller import G1Controller
    from furycube_g1.gui import FuryCubeHubWindow
    from furycube_g1.protocol.tables import DEFAULT_KEYS

    win = FuryCubeHubWindow(G1Controller(config_dir=tmp_path), auto_sync=False)
    monkeypatch.setattr(win.controller, "apply_to_device", lambda cfg: None)
    monkeypatch.setattr("furycube_g1.input_daemon.start_daemon", lambda *a, **k: True)
    # every key can lose Left Click except the one that keeps it
    for key in DEFAULT_KEYS:
        win.settings.keys[key] = 0xA00000
    win.settings.keys[1] = 0x100100
    win._apply_settings()  # must pass the guard without a modal dialog
    assert 0x100100 in win.settings.keys.values()


def test_wheel_over_unfocused_inputs_changes_nothing(app, tmp_path):
    from PyQt6.QtCore import QPoint, QPointF, Qt
    from PyQt6.QtGui import QWheelEvent
    from PyQt6.QtWidgets import QApplication

    from furycube_g1.controller import G1Controller
    from furycube_g1.gui import FuryCubeHubWindow

    win = FuryCubeHubWindow(G1Controller(config_dir=tmp_path), auto_sync=False)
    slider = win.dpi_rows[0][2]
    before = slider.value()
    event = QWheelEvent(
        QPointF(slider.width() / 2, slider.height() / 2),
        QPointF(slider.width() / 2 + 0, slider.height() / 2 + 60),
        QPoint(0, 60),
        QPoint(0, 60),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(slider, event)
    after = slider.value()
    assert before == after


def test_macro_wire_blob_roundtrip(app, tmp_path):
    from furycube_g1.controller import G1Controller
    from furycube_g1.gui import FuryCubeHubWindow
    from furycube_g1.gui.window import macro_wire_blob
    from furycube_g1.protocol import MacroDef, MacroStep

    macros = [MacroDef(name="M", repeat_mode=2, steps=[MacroStep(0x04, True, 15)])]
    blob = macro_wire_blob(macros, 0)
    assert len(blob) == 3 + 3  # header triple + one step triple
    assert blob[0] == 2 and blob[1] == 1 and blob[2] == 1

    win = FuryCubeHubWindow(G1Controller(config_dir=tmp_path), auto_sync=False)
    assert win.macro_list.count() == 0
