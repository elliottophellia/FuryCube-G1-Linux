"""Main window of the FuryCube G1 Hub GUI.

Four pages (DPI, Buttons, Performance, Macros) bound to one
:class:`G1Settings` model that is written to the mouse on Apply. The G1 has no
RGB lighting, so there is no lighting page; the scroll-speed helper is started
from the Performance page exactly like the CLI does.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..controller import G1Controller
from ..protocol import (
    HID_KEYCODES,
    G1Settings,
    MacroDef,
    MacroStep,
)
from .theme import PRO_STYLESHEET
from .widgets import (
    ASSETS_DIR,
    MACRO_REPEAT_MODES,
    PRIMARY_BUTTON_SLOTS,
    MouseDiagram,
    ShortcutDialog,
    WheelGuard,
)

#: Named key actions the G1 can assign (wire encodings from DefaultData/Mouse.json).
KEY_ACTIONS: dict[int, str] = {
    0xA00000: "Disabled",
    0x100100: "Left Click",
    0x100200: "Right Click",
    0x100400: "Middle Click",
    0x130100: "Forward",
    0x130200: "Backward",
    0x130300: "Middle (side)",
    0x100C00: "DPI Cycle",
    0x101800: "DPI+",
    0x101000: "DPI-",
    0x100800: "DPI Shift",
}

POLLING_RATES = (125, 250, 500, 1000)
DEBOUNCE_MS = (6, 8, 12)


def _snap_dpi(val: int) -> int:
    """Snap a free DPI value onto the sensor's 50 DPI grid."""
    return max(50, min(26000, round(val / 50) * 50))


class FuryCubeHubWindow(QMainWindow):
    """The application window: device status, four setting pages, sticky apply bar."""

    def __init__(self, controller: G1Controller | None = None, auto_sync: bool = True):
        super().__init__()
        self.controller = controller or G1Controller()
        self.auto_sync = auto_sync
        self.settings = G1Settings.default()
        self.dirty = False
        self.scroll_multiplier = 3
        self._loading_ui = False
        self._guard = WheelGuard(self)
        self._poll = QTimer(self)
        self._poll.timeout.connect(self._poll_live_telemetry)

        self.setWindowTitle("FURYCUBE HUB — G1 (Linux)")
        self.setWindowIcon(QIcon(str(ASSETS_DIR / "icon.png")))
        self.resize(940, 680)

        self._build_ui()
        self.setStyleSheet(PRO_STYLESHEET)
        self._guard.protect(self)
        self._refresh_profiles()
        self._on_device_changed()

        if self.auto_sync:
            QTimer.singleShot(300, self._detect_async)

    # -- construction ------------------------------------------------------

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_header())
        layout.addWidget(self._build_navbar())

        self.pages = QStackedWidget()
        for page in (
            self._build_dpi_page(),
            self._build_buttons_page(),
            self._build_perf_page(),
            self._build_macro_page(),
        ):
            self.pages.addWidget(self._wrap_scroll(page))
        layout.addWidget(self.pages, 1)

        layout.addWidget(self._build_sticky_bar())
        self.pages.currentChanged.connect(self._on_page_changed)

    def _build_header(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("headerBar")
        h = QHBoxLayout(bar)
        h.setContentsMargins(18, 10, 18, 10)

        logo = QLabel()
        pix = QPixmap(str(ASSETS_DIR / "furycube_logo.png"))
        if not pix.isNull():
            logo.setPixmap(pix.scaledToHeight(30, Qt.TransformationMode.SmoothTransformation))
        title = QLabel("FURYCUBE HUB — G1")
        title.setObjectName("title")
        f = title.font()
        f.setPointSize(15)
        f.setBold(True)
        title.setFont(f)

        self.status_badge = QLabel("detecting…")
        self.status_badge.setObjectName("badgeOffline")

        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(170)
        self.profile_combo.currentTextChanged.connect(self._on_profile_selected)
        self.btn_save_profile = QPushButton("Save Profile")
        self.btn_save_profile.clicked.connect(self._save_profile_dialog)
        self.btn_import = QPushButton("Import")
        self.btn_import.clicked.connect(self._import_profile)
        self.btn_export = QPushButton("Export")
        self.btn_export.clicked.connect(self._export_profile)

        h.addWidget(logo)
        h.addWidget(title)
        h.addStretch(1)
        h.addWidget(self.status_badge)
        h.addSpacing(18)
        h.addWidget(self.profile_combo)
        h.addWidget(self.btn_save_profile)
        h.addWidget(self.btn_import)
        h.addWidget(self.btn_export)
        return bar

    def _build_navbar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("navBar")
        h = QHBoxLayout(bar)
        h.setContentsMargins(18, 6, 18, 6)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        for index, name in enumerate(("DPI", "Buttons", "Performance", "Macros")):
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.setObjectName("navButton")
            btn.clicked.connect(lambda _c=False, i=index: self.pages.setCurrentIndex(i))
            self.nav_group.addButton(btn, index)
            h.addWidget(btn)
        h.addStretch(1)
        self.nav_group.button(0).setChecked(True)
        return bar

    def _on_page_changed(self, index: int) -> None:
        self.nav_group.button(index).setChecked(True)

    def _build_sticky_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("stickyBar")
        h = QHBoxLayout(bar)
        h.setContentsMargins(18, 10, 18, 10)
        self.dirty_lbl = QLabel("All changes saved.")
        self.btn_apply = QPushButton("Apply to Mouse")
        self.btn_apply.setObjectName("primaryButton")
        self.btn_apply.clicked.connect(self._apply_settings)
        self.btn_reset = QPushButton("Factory Reset")
        self.btn_reset.clicked.connect(self._factory_reset_mouse)
        h.addWidget(self.dirty_lbl)
        h.addStretch(1)
        h.addWidget(self.btn_reset)
        h.addWidget(self.btn_apply)
        return bar

    @staticmethod
    def _wrap_scroll(inner: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(inner)
        return scroll

    @staticmethod
    def _page_header(layout: QVBoxLayout, title: str, sub: str) -> None:
        lbl = QLabel(title)
        lbl.setObjectName("pageTitle")
        f = lbl.font()
        f.setPointSize(15)
        f.setBold(True)
        lbl.setFont(f)
        hint = QLabel(sub)
        hint.setStyleSheet("color:#8b8f96; margin-bottom:10px;")
        layout.addWidget(lbl)
        layout.addWidget(hint)

    @staticmethod
    def _hint(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("color:#8b8f96; font-size:11px;")
        return lbl

    # -- DPI page ----------------------------------------------------------

    def _build_dpi_page(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(22, 18, 22, 18)
        self._page_header(
            v,
            "DPI Stages",
            "Five stages with independent X/Y resolution; "
            "the active stage is the one the mouse cycles to first.",
        )

        self.dpi_rows: list[tuple[QCheckBox, QRadioButton, QSpinBox, QSpinBox]] = []
        for i in range(5):
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            chk = QCheckBox()
            chk.setChecked(
                i < len(self.settings.dpi_stages) and self.settings.dpi_stages[i].enabled
            )
            chk.toggled.connect(self._on_dpi_enable_toggled)
            radio = QRadioButton(f"Stage {i + 1}")
            radio.setAutoExclusive(True)
            radio.toggled.connect(lambda _c=False, k=i: self._set_active_stage(k))
            spin_x = QSpinBox()
            spin_x.setRange(50, 26000)
            spin_x.setSingleStep(50)
            spin_x.setSuffix(" dpi")
            spin_x.setFixedWidth(120)
            spin_y = QSpinBox()
            spin_y.setRange(50, 26000)
            spin_y.setSingleStep(50)
            spin_y.setSuffix(" dpi")
            spin_y.setFixedWidth(120)
            spin_x.valueChanged.connect(
                lambda val, sx=spin_x, sy=spin_y: self._on_dpi_changed(sx, sy)
            )
            spin_y.valueChanged.connect(
                lambda val, sx=spin_x, sy=spin_y: self._on_dpi_changed(sx, sy)
            )
            h.addWidget(chk)
            h.addWidget(radio)
            h.addWidget(QLabel("X"))
            h.addWidget(spin_x)
            h.addWidget(QLabel("Y"))
            h.addWidget(spin_y)
            h.addStretch(1)
            v.addWidget(row)
            self.dpi_rows.append((chk, radio, spin_x, spin_y))

        self._load_dpi_to_ui()
        v.addStretch(1)
        return page

    def _load_dpi_to_ui(self) -> None:
        self._loading_ui = True
        for i, (chk, radio, sx, sy) in enumerate(self.dpi_rows):
            stage = self.settings.dpi_stages[i] if i < len(self.settings.dpi_stages) else None
            chk.setChecked(bool(stage and stage.enabled))
            radio.setChecked(i == self.settings.active_stage)
            sx.setValue(stage.x if stage else 1600)
            sy.setValue(stage.y if stage else 1600)
        self._loading_ui = False

    def _set_active_stage(self, stage: int) -> None:
        if self._loading_ui:
            return
        self.settings.active_stage = stage
        if not self.dpi_rows[stage][0].isChecked():
            self._loading_ui = True
            self.dpi_rows[stage][0].setChecked(True)
            self._loading_ui = False
        self._on_ui_changed()

    def _on_dpi_enable_toggled(self) -> None:
        if self._loading_ui:
            return
        if not any(row[0].isChecked() for row in self.dpi_rows):
            idx = self.settings.active_stage
            self._loading_ui = True
            self.dpi_rows[idx][0].setChecked(True)
            self._loading_ui = False
            self._toast("At least one DPI stage must stay enabled.")
        self._on_ui_changed()

    def _on_dpi_changed(self, spin_x: QSpinBox, spin_y: QSpinBox) -> None:
        if self._loading_ui:
            return
        idx = next(i for i, row in enumerate(self.dpi_rows) if row[2] is spin_x)
        if idx < len(self.settings.dpi_stages):
            stage = self.settings.dpi_stages[idx]
            stage.x = _snap_dpi(spin_x.value())
            stage.y = _snap_dpi(spin_y.value())
        self._on_ui_changed()

    # -- Buttons page ------------------------------------------------------

    def _build_buttons_page(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(22, 18, 22, 18)
        self._page_header(
            v,
            "Button Assignment",
            "Click a hotspot on the mouse, then choose an action from the list below.",
        )

        self.diagram = MouseDiagram()
        self.diagram.slotClicked.connect(self._on_diagram_key_selected)
        v.addWidget(self.diagram, 1)

        self.key_combo = QComboBox()
        for key, _label in PRIMARY_BUTTON_SLOTS:
            self.key_combo.addItem(f"Key {key}", key)
        self.key_combo.currentIndexChanged.connect(self._on_key_combo_changed)
        v.addWidget(self.key_combo)

        box = QGroupBox("Action")
        gl = QGridLayout(box)
        self.action_combo = QComboBox()
        for aid, name in sorted(KEY_ACTIONS.items(), key=lambda kv: kv[1]):
            self.action_combo.addItem(name, aid)
        self.action_combo.currentIndexChanged.connect(self._on_action_changed)
        gl.addWidget(self.action_combo, 0, 0, 1, 2)
        self.btn_shortcut = QPushButton("Set keyboard shortcut…")
        self.btn_shortcut.clicked.connect(self._configure_key_shortcut)
        gl.addWidget(self.btn_shortcut, 1, 0)
        self.btn_restore_keys = QPushButton("Restore default keys")
        self.btn_restore_keys.clicked.connect(self._restore_default_keys)
        gl.addWidget(self.btn_restore_keys, 1, 1)
        v.addWidget(box)

        self._refresh_key_panel()
        return page

    def _on_diagram_key_selected(self, key: int) -> None:
        idx = self.key_combo.findData(key)
        if idx >= 0:
            self.key_combo.setCurrentIndex(idx)

    def _on_key_combo_changed(self) -> None:
        self._refresh_key_panel()

    def _refresh_key_panel(self) -> None:
        key = int(self.key_combo.currentData() or 0)
        current = self.settings.keys.get(key, 0xA00000)
        idx = self.action_combo.findData(current)
        self.action_combo.blockSignals(True)
        self.action_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.action_combo.blockSignals(False)
        self.diagram.set_selected(key)
        self.diagram.set_actions(
            {k: KEY_ACTIONS.get(v, "Custom") for k, v in self.settings.keys.items()}
        )

    def _on_action_changed(self) -> None:
        if self._loading_ui:
            return
        key = int(self.key_combo.currentData() or 0)
        new_action = int(self.action_combo.currentData())
        if new_action == 0x100100:
            pass  # left click is always allowed
        self.settings.keys[key] = new_action
        self._toast("")
        self._on_ui_changed()
        self.diagram.set_actions(
            {k: KEY_ACTIONS.get(v, "Custom") for k, v in self.settings.keys.items()}
        )

    def _configure_key_shortcut(self) -> None:
        key = int(self.key_combo.currentData() or 0)
        dialog = ShortcutDialog(parent=self)
        if dialog.exec() == dialog.DialogCode.Accepted:
            mask, hid_key = dialog.value()
            self.settings.keys[key] = (0x16 << 16) | (hid_key << 8) | mask
            self._on_ui_changed()

    def _restore_default_keys(self) -> None:
        from ..protocol.tables import DEFAULT_KEYS

        self.settings.keys = dict(DEFAULT_KEYS)
        self._refresh_key_panel()
        self._on_ui_changed()

    # -- Performance page --------------------------------------------------

    def _build_perf_page(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(22, 18, 22, 18)
        self._page_header(
            v,
            "Performance & Power",
            "Report rate, debounce, lift-off distance and the wireless sleep timers.",
        )

        box = QGroupBox("Report rate")
        gl = QGridLayout(box)
        self.polling_buttons: dict[int, QRadioButton] = {}
        for i, hz in enumerate(POLLING_RATES):
            btn = QRadioButton(f"{hz} Hz")
            btn.setChecked(hz == self.settings.polling_rate_hz)
            btn.toggled.connect(lambda _c=False, h=hz: self._on_polling_changed(h))
            gl.addWidget(btn, 0, i)
            self.polling_buttons[hz] = btn
        v.addWidget(box)

        box = QGroupBox("Sensor")
        gl = QGridLayout(box)
        gl.addWidget(QLabel("Debounce (Anti-Shake)"), 0, 0)
        self.debounce_combo = QComboBox()
        for ms in DEBOUNCE_MS:
            self.debounce_combo.addItem(f"{ms} ms", ms)
        self.debounce_combo.setCurrentIndex(DEBOUNCE_MS.index(self.settings.debounce_ms))
        self.debounce_combo.currentIndexChanged.connect(self._on_debounce_changed)
        gl.addWidget(self.debounce_combo, 0, 1)
        gl.addWidget(QLabel("Lift-off distance"), 1, 0)
        self.lod_combo = QComboBox()
        for mm in (1, 2):
            self.lod_combo.addItem(f"{mm} mm", mm)
        self.lod_combo.setCurrentIndex((1, 2).index(self.settings.lod_mm))
        self.lod_combo.currentIndexChanged.connect(self._on_lod_changed)
        gl.addWidget(self.lod_combo, 1, 1)
        self.chk_ripple = QCheckBox("Ripple control")
        self.chk_ripple.setChecked(self.settings.ripple_control)
        self.chk_ripple.toggled.connect(self._on_sensor_flag_changed)
        gl.addWidget(self.chk_ripple, 2, 0)
        self.chk_linear = QCheckBox("Linear calibration")
        self.chk_linear.setChecked(self.settings.linear_calibration)
        self.chk_linear.toggled.connect(self._on_sensor_flag_changed)
        gl.addWidget(self.chk_linear, 2, 1)
        self.chk_xy = QCheckBox("Independent X/Y DPI")
        self.chk_xy.setChecked(self.settings.xy_independent)
        self.chk_xy.toggled.connect(self._on_sensor_flag_changed)
        gl.addWidget(self.chk_xy, 3, 0, 1, 2)
        v.addWidget(box)

        box = QGroupBox("Wireless sleep timers")
        gl = QGridLayout(box)
        self.timer_combos: dict[str, QComboBox] = {}
        for row, (label, attr) in enumerate(
            [
                ("2.4 GHz idle", "sleep_24g_idle_min"),
                ("2.4 GHz deep sleep", "sleep_24g_deep_min"),
                ("Bluetooth idle", "sleep_ble_idle_min"),
                ("Bluetooth deep sleep", "sleep_ble_deep_min"),
            ]
        ):
            gl.addWidget(QLabel(label), row, 0)
            combo = QComboBox()
            for minutes in (1, 2, 3, 5, 10, 15, 30):
                combo.addItem(f"{minutes} min", minutes)
            combo.setCurrentIndex((1, 2, 3, 5, 10, 15, 30).index(getattr(self.settings, attr)))
            combo.currentIndexChanged.connect(lambda _i=False, a=attr: self._on_timer_changed(a))
            gl.addWidget(combo, row, 1)
            self.timer_combos[attr] = combo
        v.addWidget(box)

        box = QGroupBox("Scroll-speed helper")
        h = QHBoxLayout(box)
        self.scroll_slider = QSlider(Qt.Orientation.Horizontal)
        self.scroll_slider.setRange(1, 10)
        self.scroll_slider.setValue(3)
        self.scroll_lbl = QLabel("3x")
        self.scroll_slider.valueChanged.connect(self._on_scroll_speed_changed)
        h.addWidget(self.scroll_slider)
        h.addWidget(self.scroll_lbl)
        v.addWidget(box)
        v.addStretch(1)
        return page

    def _on_polling_changed(self, hz: int) -> None:
        if self._loading_ui:
            return
        self.settings.polling_rate_hz = hz
        self._on_ui_changed()

    def _on_debounce_changed(self) -> None:
        if self._loading_ui:
            return
        self.settings.debounce_ms = int(self.debounce_combo.currentData())
        self._on_ui_changed()

    def _on_lod_changed(self) -> None:
        if self._loading_ui:
            return
        self.settings.lod_mm = int(self.lod_combo.currentData())
        self._on_ui_changed()

    def _on_sensor_flag_changed(self) -> None:
        if self._loading_ui:
            return
        self.settings.ripple_control = self.chk_ripple.isChecked()
        self.settings.linear_calibration = self.chk_linear.isChecked()
        self.settings.xy_independent = self.chk_xy.isChecked()
        self._on_ui_changed()

    def _on_timer_changed(self, attr: str) -> None:
        if self._loading_ui:
            return
        setattr(self.settings, attr, int(self.timer_combos[attr].currentData()))
        self._on_ui_changed()

    def _on_scroll_speed_changed(self, val: int) -> None:
        self.scroll_lbl.setText(f"{val}x")
        self.scroll_multiplier = val

    # -- Macros page -------------------------------------------------------

    def _build_macro_page(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(22, 18, 22, 18)
        self._page_header(v, "Macros", "Edit a macro slot, then upload it to the mouse.")

        self.macro_list = QListWidget()
        self.macro_list.currentRowChanged.connect(self._on_macro_slot_selected)
        v.addWidget(self.macro_list)

        box = QGroupBox("Macro")
        gl = QGridLayout(box)
        self.macro_name = QLineEdit()
        self.macro_name.setPlaceholderText("Macro name (16 characters)")
        self.macro_name.textChanged.connect(self._on_macro_meta_changed)
        gl.addWidget(QLabel("Name"), 0, 0)
        gl.addWidget(self.macro_name, 0, 1)
        self.macro_repeat_mode = QComboBox()
        for mode, label in MACRO_REPEAT_MODES:
            self.macro_repeat_mode.addItem(label, mode)
        self.macro_repeat_mode.currentIndexChanged.connect(self._on_macro_meta_changed)
        gl.addWidget(QLabel("Release mode"), 1, 0)
        gl.addWidget(self.macro_repeat_mode, 1, 1)
        self.macro_repeat_count = QSpinBox()
        self.macro_repeat_count.setRange(1, 255)
        self.macro_repeat_count.valueChanged.connect(self._on_macro_meta_changed)
        gl.addWidget(QLabel("Repeat count"), 2, 0)
        gl.addWidget(self.macro_repeat_count, 2, 1)
        v.addWidget(box)

        box = QGroupBox("Steps")
        h = QHBoxLayout(box)
        self.macro_steps = QTableWidget(0, 3)
        self.macro_steps.setHorizontalHeaderLabels(("Key", "Action", "Delay (ms)"))
        self.macro_steps.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        h.addWidget(self.macro_steps, 1)
        col = QVBoxLayout()
        self.btn_macro_add = QPushButton("Add key press")
        self.btn_macro_add.clicked.connect(lambda: self._add_macro_step(pressed=True))
        self.btn_macro_add_rel = QPushButton("Add key release")
        self.btn_macro_add_rel.clicked.connect(lambda: self._add_macro_step(pressed=False))
        self.btn_macro_del = QPushButton("Remove step")
        self.btn_macro_del.clicked.connect(self._remove_macro_step)
        self.btn_macro_clear = QPushButton("Clear")
        self.btn_macro_clear.clicked.connect(self._clear_macro_steps)
        for btn in (
            self.btn_macro_add,
            self.btn_macro_add_rel,
            self.btn_macro_del,
            self.btn_macro_clear,
        ):
            col.addWidget(btn)
        col.addStretch(1)
        h.addLayout(col)
        v.addWidget(box, 1)

        self.btn_macro_upload = QPushButton("Upload to mouse")
        self.btn_macro_upload.setObjectName("primaryButton")
        self.btn_macro_upload.clicked.connect(self._upload_current_macro)
        v.addWidget(self.btn_macro_upload)

        self._load_macros_to_ui()
        return page

    def _load_macros_to_ui(self) -> None:
        self._loading_ui = True
        self.macro_list.clear()
        for i, macro in enumerate(self.settings.macros):
            self.macro_list.addItem(f"{i + 1}. {macro.name}")
        self._loading_ui = False
        if self.settings.macros:
            self.macro_list.setCurrentRow(0)

    def _on_macro_slot_selected(self, row: int) -> None:
        if self._loading_ui or not (0 <= row < len(self.settings.macros)):
            return
        macro = self.settings.macros[row]
        self._loading_ui = True
        self.macro_name.setText(macro.name)
        self.macro_repeat_mode.setCurrentIndex(macro.repeat_mode - 1)
        self.macro_repeat_count.setValue(macro.repeat_count)
        self.macro_steps.setRowCount(0)
        for step in macro.steps:
            self._append_macro_row(step)
        self._loading_ui = False

    def _append_macro_row(self, step: MacroStep) -> None:
        row = self.macro_steps.rowCount()
        self.macro_steps.insertRow(row)
        self.macro_steps.setItem(
            row, 0, QTableWidgetItem(HID_KEYCODES.get(step.keycode, str(step.keycode)))
        )
        self.macro_steps.setItem(row, 1, QTableWidgetItem("Press" if step.pressed else "Release"))
        self.macro_steps.setItem(row, 2, QTableWidgetItem(str(step.delay_ms)))

    def _add_macro_step(self, pressed: bool) -> None:
        if not self.settings.macros:
            self.settings.macros = [MacroDef()]
            self._load_macros_to_ui()
            self.macro_list.setCurrentRow(0)
        macro = self.settings.macros[self.macro_list.currentRow()]
        macro.steps.append(MacroStep(0x04, pressed=pressed))
        self._append_macro_row(macro.steps[-1])
        self._on_ui_changed()

    def _remove_macro_step(self) -> None:
        row = self.macro_steps.currentRow()
        if row < 0 or not self.settings.macros:
            return
        macro = self.settings.macros[self.macro_list.currentRow()]
        if 0 <= row < len(macro.steps):
            del macro.steps[row]
            self.macro_steps.removeRow(row)
            self._on_ui_changed()

    def _clear_macro_steps(self) -> None:
        if not self.settings.macros:
            return
        macro = self.settings.macros[self.macro_list.currentRow()]
        macro.steps.clear()
        self.macro_steps.setRowCount(0)
        self._on_ui_changed()

    def _on_macro_meta_changed(self) -> None:
        if self._loading_ui or not self.settings.macros:
            return
        row = self.macro_list.currentRow()
        if row < 0:
            return
        macro = self.settings.macros[row]
        macro.name = self.macro_name.text()[:16]
        macro.repeat_mode = int(self.macro_repeat_mode.currentData())
        macro.repeat_count = int(self.macro_repeat_count.value())
        self._load_macros_to_ui()
        self._loading_ui = True
        self.macro_list.setCurrentRow(row)
        self._loading_ui = False
        self._on_ui_changed()

    def _upload_current_macro(self) -> None:
        row = self.macro_list.currentRow()
        if row < 0 or not self.settings.macros:
            return
        try:
            blob = macro_wire_blob(self.settings.macros, row)
            self.controller.write_macros(blob)
            self.controller.save_macros(self.settings.macros)
            self._toast(f"Macro {row + 1} uploaded.")
        except Exception as exc:  # noqa: BLE001 - UI must never crash
            QMessageBox.warning(self, "Upload failed", str(exc))

    # -- device sync ---------------------------------------------------------

    def _detect_async(self) -> None:
        info = self.controller.detect()
        if info is None:
            self._set_status("offline", "No G1 detected")
            return
        self._set_status("online", f"{'Wired' if self.controller.link.wired else '2.4 GHz'} link")
        try:
            self.settings = self.controller.read_from_device(self.settings)
            self._load_all_ui()
        except Exception as exc:  # noqa: BLE001 - UI must never crash
            self._toast(str(exc))
        self._poll.start(2000)

    def _on_device_changed(self) -> None:
        if self.controller.device is None:
            self._set_status("offline", "No G1 detected")

    def _poll_live_telemetry(self) -> None:
        try:
            events = self.controller.poll_telemetry()
        except Exception:  # noqa: BLE001
            self._poll.stop()
            return
        for ev in events:
            if ev.kind == "profile":
                self.settings.active_stage = min(ev.index, len(self.settings.dpi_stages) - 1)
                self._load_dpi_to_ui()

    # -- profiles -----------------------------------------------------------

    def _refresh_profiles(self) -> None:
        current = self.profile_combo.currentText()
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        for name in self.controller.list_profiles() or ["Default"]:
            self.profile_combo.addItem(name)
        if current and self.profile_combo.findText(current) >= 0:
            self.profile_combo.setCurrentText(current)
        self.profile_combo.blockSignals(False)

    def _on_profile_selected(self, name: str) -> None:
        if not name or self._loading_ui:
            return
        try:
            self.settings = self.controller.load_profile(name)
        except FileNotFoundError:
            self.settings = G1Settings.default()
        self._load_all_ui()

    def _save_profile_dialog(self) -> None:
        name, ok = QInputDialog.getText(self, "Save profile", "Profile name:", text="Default")
        if ok and name.strip():
            self.controller.save_profile(name.strip(), self.settings)
            self._refresh_profiles()

    def _add_profile(self) -> None:
        self._save_profile_dialog()

    def _import_profile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import profile", "", "Profiles (*.json)")
        if not path:
            return
        self.settings = G1Settings.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
        self._load_all_ui()

    def _export_profile(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export profile", "", "Profiles (*.json)")
        if not path:
            return
        Path(path).write_text(json.dumps(self.settings.to_dict(), indent=2), encoding="utf-8")

    def _factory_reset_mouse(self) -> None:
        confirm = QMessageBox.question(
            self, "Factory reset", "Restore the mouse to factory defaults?"
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        try:
            self.settings = self.controller.factory_reset_device()
            self._load_all_ui()
            self._toast("Factory defaults restored.")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Reset failed", str(exc))

    def _apply_settings(self) -> None:
        if not self.settings.keys or not any(v == 0x100100 for v in self.settings.keys.values()):
            QMessageBox.warning(
                self,
                "Left-Click Safety Guard",
                "At least one physical button must stay assigned to Left Click.",
            )
            return
        try:
            self.controller.apply_to_device(self.settings)
            if self.profile_combo.currentText():
                self.controller.save_profile(self.profile_combo.currentText(), self.settings)
            from ..input_daemon import start_daemon

            start_daemon(self.scroll_multiplier, 0)
            self._set_dirty(False)
            self._toast("Settings written to the FuryCube G1.")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Apply failed", str(exc))

    # -- shared --------------------------------------------------------------

    def _load_all_ui(self) -> None:
        self._load_dpi_to_ui()
        self._refresh_key_panel()
        self._load_macros_to_ui()
        self._set_dirty(False)

    def _set_dirty(self, dirty: bool) -> None:
        self.dirty = dirty
        self.dirty_lbl.setText("Unsaved changes." if dirty else "All changes saved.")
        self.btn_apply.setEnabled(dirty or True)

    def _on_ui_changed(self) -> None:
        if not self._loading_ui:
            self._set_dirty(True)

    def _set_status(self, obj: str, text: str) -> None:
        self.status_badge.setText(text)
        self.status_badge.setObjectName("badgeOnline" if obj == "online" else "badgeOffline")
        self.status_badge.setStyleSheet("")

    def _toast(self, text: str) -> None:
        self.dirty_lbl.setText(
            text if text else ("Unsaved changes." if self.dirty else "All changes saved.")
        )


def macro_wire_blob(macros: list[MacroDef], row: int) -> bytes:
    """Encode the macro slot table for a single macro as subfn 9 writes it.

    Each slot is three bytes: ``(mode, repeat_count, step_count)`` followed by
    the raw (keycode, pressed, delay) steps.
    """
    if not 0 <= row < len(macros):
        raise ValueError("macro row out of range")
    macro = macros[row]
    blob = bytearray()
    blob += bytes([macro.repeat_mode, macro.repeat_count, len(macro.steps) & 0xFF])
    for step in macro.steps[:49]:
        blob += bytes([step.keycode, 0x01 if step.pressed else 0x00, step.delay_ms & 0xFF])
    return bytes(blob)


def main() -> int:
    """Entry point of ``furycube-g1-hub``."""
    app = QApplication(sys.argv)
    app.setApplicationName("FuryCube G1 Hub")
    window = FuryCubeHubWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
