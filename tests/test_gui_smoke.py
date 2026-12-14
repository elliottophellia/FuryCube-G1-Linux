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
    win.fire_delay_spin.setValue(30)
    assert win.settings.fire_delay_ms == 30
    assert "Unsaved" in win.dirty_lbl.text()


def test_left_click_guard_keeps_one_left_click(app, tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox

    from furycube_g1.controller import G1Controller
    from furycube_g1.gui import FuryCubeHubWindow

    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)
    win = FuryCubeHubWindow(G1Controller(config_dir=tmp_path), auto_sync=False)
    combo = win.button_combos[0]
    combo.setCurrentIndex(combo.findData(2))  # try to turn the only Left Click into Right Click
    assert 1 in win.settings.buttons


def test_wheel_over_unfocused_inputs_changes_nothing(app, tmp_path):
    from PyQt6.QtCore import QPoint, QPointF, Qt
    from PyQt6.QtGui import QWheelEvent
    from PyQt6.QtWidgets import QApplication

    from furycube_g1.controller import G1Controller
    from furycube_g1.gui import FuryCubeHubWindow

    win = FuryCubeHubWindow(G1Controller(config_dir=tmp_path), auto_sync=False)
    win.show()
    before = (
        win.sleep_spin.value(),
        win.debounce_slider.value(),
        win.light_mode_combo.currentIndex(),
    )
    for widget in (win.sleep_spin, win.debounce_slider, win.light_mode_combo):
        event = QWheelEvent(
            QPointF(5, 5),
            QPointF(5, 5),
            QPoint(0, 0),
            QPoint(0, -120),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QApplication.sendEvent(widget, event)
    after = (
        win.sleep_spin.value(),
        win.debounce_slider.value(),
        win.light_mode_combo.currentIndex(),
    )
    assert before == after
