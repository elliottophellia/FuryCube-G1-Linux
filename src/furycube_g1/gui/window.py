"""Main window of the FuryCube Hub GUI."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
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
    BUTTON_ACTIONS,
    DEFAULT_BUTTON_IDS,
    HID_KEYCODES,
    HID_KEYNAMES,
    LIGHT_MODES,
    POLLING_RATES_HZ,
    G1Settings,
    MacroDef,
    MacroStep,
)
from .theme import PRO_STYLESHEET
from .widgets import (
    ASSETS_DIR,
    MACRO_REPEAT_MODES,
    POLLING_SUBTITLES,
    PRESET_COLORS,
    PRIMARY_BUTTON_SLOTS,
    MouseDiagram,
    ShortcutDialog,
    WheelGuard,
    format_shortcut,
)
from .workers import DeviceWorker


def _snap_dpi(val: int) -> int:
    val = max(50, min(22000, int(val)))
    step = 50 if val <= 10000 else 100
    return max(50, min(22000, round(val / step) * step))


class FuryCubeHubWindow(QMainWindow):
    def __init__(self, controller: G1Controller | None = None, auto_sync: bool = True):
        super().__init__()
        self.controller = controller or G1Controller()
        self.settings = G1Settings()
        self.macros: list[MacroDef] = self._ensure_eight_macros(self.controller.load_macros())
        self._current_macro_idx = 0
        self._loading_ui = False
        self._worker: DeviceWorker | None = None
        self._battery_pct: int | None = None
        self._charging: bool = False

        self.setWindowTitle("FURYCUBE HUB — G1 (Linux)")
        self.resize(1240, 800)
        icon_path = ASSETS_DIR / "icon.png"
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))

        self._build_ui()
        self._refresh_profiles()
        self._load_macros_to_ui()
        self._load_settings_to_ui(self.settings)
        self._refresh_device_status()

        self._telemetry_timer = QTimer(self)
        self._telemetry_timer.setInterval(650)
        self._telemetry_timer.timeout.connect(self._poll_live_telemetry)
        if auto_sync:
            self._ensure_input_daemon()
            self._telemetry_timer.start()
            if self.controller.device_info is not None:
                self._sync_from_device(silent=True)

    def _ensure_input_daemon(self) -> None:
        from ..input_daemon import daemon_pid, start_daemon

        need = self.settings.scroll_multiplier > 1 or self.settings.soft_fire
        if need and daemon_pid() is None:
            start_daemon(
                self.settings.scroll_multiplier,
                self.settings.fire_delay_ms if self.settings.soft_fire else 0,
            )

    @staticmethod
    def _ensure_eight_macros(loaded: list[MacroDef]) -> list[MacroDef]:
        out = list(loaded[:8])
        while len(out) < 8:
            out.append(MacroDef(name=f"Macro {len(out) + 1}"))
        return out

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.setSpacing(12)

        # Header: device identity + status | profile + menu
        top = QFrame()
        top.setObjectName("TopBar")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(20, 12, 20, 12)
        tl.setSpacing(12)

        logo_lbl = QLabel()
        logo_path = ASSETS_DIR / "furycube_logo.png"
        if logo_path.is_file():
            logo_lbl.setPixmap(
                QPixmap(str(logo_path)).scaledToHeight(
                    24, Qt.TransformationMode.SmoothTransformation
                )
            )
        title_lbl = QLabel("FURYCUBE G11")
        title_lbl.setStyleSheet("font-size:15px; font-weight:700;")
        tl.addWidget(logo_lbl)
        tl.addWidget(title_lbl)
        tl.addSpacing(8)

        self.status_lbl = QLabel("● Checking...")
        tl.addWidget(self.status_lbl)
        self.battery_lbl = QLabel("")
        self.battery_lbl.setObjectName("BadgeBattery")
        tl.addWidget(self.battery_lbl)
        tl.addStretch()

        tl.addWidget(QLabel("Profile"))
        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(150)
        self.profile_combo.currentTextChanged.connect(self._on_profile_selected)
        tl.addWidget(self.profile_combo)

        self.sync_btn = QPushButton("Read from mouse")
        self.sync_btn.setObjectName("Ghost")
        self.sync_btn.setToolTip("Load the settings currently stored in the mouse")
        self.sync_btn.clicked.connect(lambda: self._sync_from_device(silent=False))
        tl.addWidget(self.sync_btn)

        menu_btn = QPushButton("More  ▾")
        menu_btn.setObjectName("Ghost")
        menu = QMenu(menu_btn)
        menu.addAction("New profile...", self._add_profile)
        menu.addAction("Rename profile...", self._rename_profile)
        menu.addAction("Delete profile", self._delete_profile)
        menu.addSeparator()
        menu.addAction("Import profile...", self._import_profile)
        menu.addAction("Export profile...", self._export_profile)
        menu.addSeparator()
        menu.addAction("Detect mouse again", self._refresh_device_status)
        self.factory_btn = menu.addAction("Factory reset mouse...", self._factory_reset_mouse)
        menu_btn.setMenu(menu)
        tl.addWidget(menu_btn)

        outer.addWidget(top)

        # Main Body: Sidebar + Stacked Pages
        body = QHBoxLayout()
        body.setSpacing(12)
        outer.addLayout(body, 1)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(210)
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(12, 16, 12, 16)
        sl.setSpacing(4)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        nav_items = ["Buttons", "DPI", "Performance", "Lighting && Power", "Macros"]
        for idx, text in enumerate(nav_items):
            btn = QPushButton(text)
            btn.setObjectName("NavBtn")
            btn.setCheckable(True)
            if idx == 0:
                btn.setChecked(True)
            self.nav_group.addButton(btn, idx)
            btn.clicked.connect(lambda _c=False, i=idx: self.pages.setCurrentIndex(i))
            sl.addWidget(btn)

        sl.addStretch()
        self.summary_lbl = QLabel()
        self.summary_lbl.setWordWrap(True)
        self.summary_lbl.setObjectName("Hint")
        sl.addWidget(self.summary_lbl)
        self.toast_lbl = QLabel("")
        self.toast_lbl.setWordWrap(True)
        self.toast_lbl.setObjectName("Hint")
        sl.addWidget(self.toast_lbl)
        body.addWidget(sidebar)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._wrap_scroll(self._build_buttons_page()))
        self.pages.addWidget(self._wrap_scroll(self._build_dpi_page()))
        self.pages.addWidget(self._wrap_scroll(self._build_perf_page()))
        self.pages.addWidget(self._wrap_scroll(self._build_light_page()))
        self.pages.addWidget(self._wrap_scroll(self._build_macro_page()))
        body.addWidget(self.pages, 1)
        self._wheel_guard = WheelGuard(self)
        self._wheel_guard.protect(self.pages)

        # Sticky apply bar
        bar = QFrame()
        bar.setObjectName("BottomBar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(18, 10, 18, 10)
        self.dirty_lbl = QLabel("● All changes saved to mouse")
        self.dirty_lbl.setStyleSheet("color:#4cb782; font-weight:500;")
        bl.addWidget(self.dirty_lbl)
        bl.addStretch()
        self.apply_btn = QPushButton("Apply to mouse")
        self.apply_btn.setObjectName("Primary")
        self.apply_btn.clicked.connect(self._apply_to_device)
        bl.addWidget(self.apply_btn)
        outer.addWidget(bar)

    @staticmethod
    def _wrap_scroll(inner: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(inner)
        return scroll

    @staticmethod
    def _page_header(layout: QVBoxLayout, title: str, sub: str) -> None:
        t = QLabel(title)
        t.setObjectName("PageTitle")
        d = QLabel(sub)
        d.setObjectName("PageSub")
        d.setWordWrap(True)
        layout.addWidget(t)
        layout.addWidget(d)
        layout.addSpacing(4)

    @staticmethod
    def _hint(text: str) -> QLabel:
        h = QLabel(text)
        h.setObjectName("Hint")
        h.setWordWrap(True)
        return h

    def _build_dpi_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)
        self._page_header(
            layout,
            "DPI",
            "Pointer speed. Pick up to 8 stages and switch between them with the DPI button on the mouse.",
        )

        pill_box = QGroupBox("Active stage")
        pl = QHBoxLayout(pill_box)
        pl.setSpacing(8)
        self.stage_pill_group = QButtonGroup(self)
        self.stage_pills: list[QPushButton] = []
        for i in range(8):
            pill = QPushButton(f"S{i + 1}\n800")
            pill.setObjectName("StagePill")
            pill.setCheckable(True)
            self.stage_pill_group.addButton(pill, i + 1)
            pill.clicked.connect(lambda _c=False, st=i + 1: self._set_active_stage(st))
            pl.addWidget(pill)
            self.stage_pills.append(pill)
        layout.addWidget(pill_box)

        edit_box = QGroupBox("Stages")
        grid = QGridLayout(edit_box)
        grid.setVerticalSpacing(10)
        grid.setHorizontalSpacing(10)

        self.dpi_checks: list[QCheckBox] = []
        self.dpi_sliders: list[QSlider] = []
        self.dpi_spins: list[QSpinBox] = []
        self.dpi_color_btns: list[QPushButton] = []

        for i in range(8):
            chk = QCheckBox(f"Stage {i + 1}")
            chk.toggled.connect(self._on_dpi_enable_toggled)

            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(50, 22000)
            slider.setSingleStep(50)

            spin = QSpinBox()
            spin.setRange(50, 22000)
            spin.setSingleStep(50)
            spin.setSuffix(" DPI")
            spin.setFixedWidth(115)

            slider.valueChanged.connect(lambda v, sp=spin: self._on_dpi_slider(v, sp))
            spin.valueChanged.connect(lambda v, sl=slider: self._on_dpi_spin(v, sl))

            cbtn = QPushButton("Color")
            cbtn.setFixedWidth(82)
            cbtn.clicked.connect(lambda _c=False, idx=i: self._pick_dpi_color(idx))

            grid.addWidget(chk, i, 0)
            grid.addWidget(slider, i, 1)
            grid.addWidget(spin, i, 2)
            grid.addWidget(cbtn, i, 3)

            self.dpi_checks.append(chk)
            self.dpi_sliders.append(slider)
            self.dpi_spins.append(spin)
            self.dpi_color_btns.append(cbtn)

        layout.addWidget(edit_box)
        layout.addStretch()
        return page

    def _build_perf_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)
        self._page_header(
            layout, "Performance", "Tracking and click behaviour. The defaults suit most people."
        )

        rate_box = QGroupBox("Report rate")
        rl = QHBoxLayout(rate_box)
        rl.setSpacing(10)
        self.rate_group = QButtonGroup(self)
        self.rate_btns: dict[int, QPushButton] = {}
        for hz in POLLING_RATES_HZ.values():
            b = QPushButton(POLLING_SUBTITLES[hz])
            b.setObjectName("Segment")
            b.setCheckable(True)
            self.rate_group.addButton(b, hz)
            b.clicked.connect(self._on_ui_changed)
            rl.addWidget(b)
            self.rate_btns[hz] = b
        rate_box.layout().addWidget(
            self._hint("Higher = smoother cursor but uses more battery.")
        ) if False else None
        layout.addWidget(rate_box)
        layout.addWidget(
            self._hint(
                "Higher = smoother cursor but uses more battery. 1000 Hz is recommended for gaming."
            )
        )

        lod_box = QGroupBox("Lift-off distance")
        ll = QHBoxLayout(lod_box)
        ll.setSpacing(10)
        self.lod_group = QButtonGroup(self)
        self.lod_btns: dict[int, QPushButton] = {}
        for mm in (1, 2):
            b = QPushButton(f"{mm} MM")
            b.setObjectName("Segment")
            b.setCheckable(True)
            self.lod_group.addButton(b, mm)
            b.clicked.connect(self._on_ui_changed)
            ll.addWidget(b)
            self.lod_btns[mm] = b
        layout.addWidget(lod_box)
        layout.addWidget(
            self._hint(
                "How high you can lift the mouse before it stops tracking. 1 mm suits low sensitivity play."
            )
        )

        deb_box = QGroupBox("Click response time")
        dl = QHBoxLayout(deb_box)
        self.debounce_slider = QSlider(Qt.Orientation.Horizontal)
        self.debounce_slider.setRange(2, 25)
        self.debounce_lbl = QLabel("8 ms")
        self.debounce_lbl.setFixedWidth(56)
        self.debounce_lbl.setStyleSheet("font-weight:700; color:#8f98f0;")
        self.debounce_slider.valueChanged.connect(
            lambda v: (self.debounce_lbl.setText(f"{v * 2} ms"), self._on_ui_changed())
        )
        dl.addWidget(QLabel("4 ms"))
        dl.addWidget(self.debounce_slider, 1)
        dl.addWidget(QLabel("50 ms"))
        dl.addSpacing(12)
        dl.addWidget(self.debounce_lbl)
        layout.addWidget(deb_box)
        layout.addWidget(self._hint("Lower = faster clicks but may double-click on worn switches."))

        sensor_box = QGroupBox("Sensor options")
        sg = QGridLayout(sensor_box)
        sg.setSpacing(10)
        self.chk_motion_sync = QCheckBox("Motion Sync - smoother tracking")
        self.chk_angle_snap = QCheckBox("Angle Snap - straighten lines")
        self.chk_ripple_control = QCheckBox("Ripple Control - smooth at high DPI")
        self.chk_move_wake = QCheckBox("Switch lighting with keys 2 + 4")
        for idx, cb in enumerate(
            (self.chk_motion_sync, self.chk_angle_snap, self.chk_ripple_control, self.chk_move_wake)
        ):
            cb.toggled.connect(self._on_ui_changed)
            sg.addWidget(cb, idx // 2, idx % 2)
        layout.addWidget(sensor_box)
        layout.addStretch()
        return page

    def _build_light_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)
        self._page_header(
            layout,
            "Lighting & Power",
            "Choose a lighting effect and when the mouse should dim or sleep to save battery.",
        )

        light_box = QGroupBox("Lighting effect")
        lg = QGridLayout(light_box)
        lg.setSpacing(12)

        lg.addWidget(QLabel("Effect"), 0, 0)
        self.light_mode_combo = QComboBox()
        for mid, name in LIGHT_MODES.items():
            self.light_mode_combo.addItem(f"{mid}. {name}", mid)
        self.light_mode_combo.currentIndexChanged.connect(self._on_light_mode_changed)
        lg.addWidget(self.light_mode_combo, 0, 1, 1, 2)

        lg.addWidget(QLabel("Brightness (Static modes)"), 1, 0)
        self.brightness_slider = QSlider(Qt.Orientation.Horizontal)
        self.brightness_slider.setRange(1, 8)
        self.brightness_val = QLabel("8")
        self.brightness_slider.valueChanged.connect(
            lambda v: (self.brightness_val.setText(str(v)), self._on_ui_changed())
        )
        lg.addWidget(self.brightness_slider, 1, 1)
        lg.addWidget(self.brightness_val, 1, 2)

        lg.addWidget(QLabel("Animation speed"), 2, 0)
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setRange(4, 8)
        self.speed_val = QLabel("6")
        self.speed_slider.valueChanged.connect(
            lambda v: (self.speed_val.setText(str(v)), self._on_ui_changed())
        )
        lg.addWidget(self.speed_slider, 2, 1)
        lg.addWidget(self.speed_val, 2, 2)

        lg.addWidget(QLabel("Color"), 3, 0)
        color_row = QHBoxLayout()
        self.light_color_btn = QPushButton("Pick color...")
        self.light_color_btn.clicked.connect(self._pick_light_color)
        color_row.addWidget(self.light_color_btn)
        self.preset_swatches: list[QPushButton] = []
        for rgb in PRESET_COLORS:
            sw = QPushButton()
            sw.setFixedSize(26, 26)
            sw.setObjectName("Swatch")
            sw.setStyleSheet(f"background-color: rgb({rgb[0]},{rgb[1]},{rgb[2]});")
            sw.clicked.connect(lambda _c=False, c=rgb: self._set_light_color(c))
            color_row.addWidget(sw)
            self.preset_swatches.append(sw)
        color_row.addStretch()
        lg.addLayout(color_row, 3, 1, 1, 2)
        layout.addWidget(light_box)

        pwr_box = QGroupBox("Power saving")
        pg = QGridLayout(pwr_box)
        pg.setSpacing(12)
        pg.addWidget(QLabel("Dim lights after idle (0.5 - 30 min)"), 0, 0)
        self.light_sleep_spin = QDoubleSpinBox()
        self.light_sleep_spin.setRange(0.5, 30.0)
        self.light_sleep_spin.setSingleStep(0.5)
        self.light_sleep_spin.setDecimals(1)
        self.light_sleep_spin.setSuffix(" min")
        self.light_sleep_spin.valueChanged.connect(self._on_ui_changed)
        pg.addWidget(self.light_sleep_spin, 0, 1)

        pg.addWidget(QLabel("Deep sleep after idle (1 - 60 min)"), 1, 0)
        self.sleep_spin = QSpinBox()
        self.sleep_spin.setRange(1, 60)
        self.sleep_spin.setSuffix(" min")
        self.sleep_spin.valueChanged.connect(self._on_ui_changed)
        pg.addWidget(self.sleep_spin, 1, 1)
        layout.addWidget(pwr_box)
        layout.addStretch()
        return page

    def _build_buttons_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setSpacing(12)
        self._page_header(
            layout,
            "Buttons",
            "Choose what each button does. At least one button must stay as Left Click.",
        )

        box = QGroupBox("Click a button on the mouse to change what it does")
        hl = QHBoxLayout(box)
        hl.setSpacing(18)
        self.diagram = MouseDiagram()
        hl.addWidget(self.diagram, 5)
        right_col = QVBoxLayout()
        self.slot_list = QListWidget()
        self.slot_list.setFixedHeight(250)
        self.slot_list.setMinimumWidth(280)
        right_col.addWidget(self.slot_list)
        self.slot_stack = QStackedWidget()
        right_col.addWidget(self.slot_stack)
        right_col.addStretch()
        hl.addLayout(right_col, 3)
        self._slot_index: dict[int, int] = {}

        self.button_combos: dict[int, QComboBox] = {}
        self.shortcut_btns: dict[int, QPushButton] = {}
        self.macro_slot_combos: dict[int, QComboBox] = {}

        sorted_actions = sorted(BUTTON_ACTIONS.items(), key=lambda kv: kv[0])
        for slot, lbl in PRIMARY_BUTTON_SLOTS:
            card = QFrame()
            card.setObjectName("Card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(12, 10, 12, 10)
            cl.setSpacing(6)

            title = QLabel(lbl)
            title.setStyleSheet("font-size:15px; font-weight:600;")
            combo = QComboBox()
            for bid, (name, _, _, _) in sorted_actions:
                combo.addItem(name, bid)
            combo.currentIndexChanged.connect(lambda _i=0, s=slot: self._on_button_combo_changed(s))

            cl.addWidget(title)
            cl.addWidget(combo)

            sub_row = QHBoxLayout()
            sc_btn = QPushButton("Set Shortcut...")
            sc_btn.setVisible(False)
            sc_btn.clicked.connect(lambda _c=False, s=slot: self._configure_slot_shortcut(s))
            sub_row.addWidget(sc_btn)

            mc_combo = QComboBox()
            mc_combo.setVisible(False)
            for m_idx in range(8):
                mc_combo.addItem(f"Slot {m_idx + 1}: {self.macros[m_idx].name}", m_idx)
            mc_combo.currentIndexChanged.connect(
                lambda _i=0, s=slot: self._on_slot_macro_changed(s)
            )
            sub_row.addWidget(mc_combo)
            cl.addLayout(sub_row)

            self._slot_index[slot] = self.slot_stack.addWidget(card)
            self.button_combos[slot] = combo
            self.shortcut_btns[slot] = sc_btn
            self.macro_slot_combos[slot] = mc_combo

        self.diagram.slotClicked.connect(self._select_slot)
        self.slot_list.currentRowChanged.connect(
            lambda row: self._select_slot(PRIMARY_BUTTON_SLOTS[row][0]) if row >= 0 else None
        )
        layout.addWidget(box)
        self._select_slot(PRIMARY_BUTTON_SLOTS[0][0])

        fire_box = QGroupBox("Fire button (auto-click)")
        fl = QGridLayout(fire_box)
        fl.setSpacing(10)
        fl.addWidget(QLabel("Time between clicks (smaller = faster)"), 0, 0, 1, 2)
        self.fire_slider = QSlider(Qt.Orientation.Horizontal)
        self.fire_slider.setRange(1, 25)  # x10 ms
        self.fire_slider.valueChanged.connect(lambda v: self._on_fire_delay_changed(v * 10))
        fl.addWidget(self.fire_slider, 1, 0, 1, 3)
        self.fire_delay_spin = QSpinBox()
        self.fire_delay_spin.setRange(10, 250)
        self.fire_delay_spin.setSingleStep(10)
        self.fire_delay_spin.setSuffix(" ms")
        self.fire_delay_spin.setFixedWidth(120)
        self.fire_delay_spin.valueChanged.connect(self._on_fire_delay_changed)
        fl.addWidget(self.fire_delay_spin, 1, 3)
        self.fire_cps_lbl = QLabel("")
        self.fire_cps_lbl.setStyleSheet("color:#8f98f0; font-weight:700;")
        fl.addWidget(self.fire_cps_lbl, 2, 0, 1, 2)
        preset_row = QHBoxLayout()
        for label, ms in (
            ("MAX 10 ms", 10),
            ("Fast 20 ms", 20),
            ("Medium 50 ms", 50),
            ("Slow 100 ms", 100),
        ):
            pb = QPushButton(label)
            pb.clicked.connect(lambda _c=False, v=ms: self.fire_delay_spin.setValue(v))
            preset_row.addWidget(pb)
        preset_row.addStretch()
        fl.addLayout(preset_row, 3, 0, 1, 4)
        layout.addWidget(fire_box)

        scroll_box = QGroupBox("Scroll wheel speed")
        sl2 = QGridLayout(scroll_box)
        sl2.setSpacing(10)
        self.scroll_slider = QSlider(Qt.Orientation.Horizontal)
        self.scroll_slider.setRange(1, 10)
        self.scroll_slider.valueChanged.connect(self._on_scroll_speed_changed)
        sl2.addWidget(QLabel("Normal"), 0, 0)
        sl2.addWidget(self.scroll_slider, 0, 1)
        sl2.addWidget(QLabel("10x"), 0, 2)
        self.scroll_lbl = QLabel("1x")
        self.scroll_lbl.setFixedWidth(60)
        self.scroll_lbl.setStyleSheet("font-weight:700; color:#8f98f0;")
        sl2.addWidget(self.scroll_lbl, 0, 3)
        self.scroll_status_lbl = QLabel("")
        self.scroll_status_lbl.setStyleSheet("color:#7f93b5; font-size:11px;")
        sl2.addWidget(self.scroll_status_lbl, 1, 0, 1, 4)
        layout.addWidget(scroll_box)
        layout.addWidget(
            self._hint(
                "Fire: hold the button to click repeatedly. Scroll: multiplies each wheel notch. Both need the background helper, started automatically on Apply."
            )
        )

        row = QHBoxLayout()
        restore_btn = QPushButton("Reset all buttons to default")
        restore_btn.clicked.connect(self._restore_default_buttons)
        row.addWidget(restore_btn)
        row.addStretch()
        layout.addLayout(row)
        layout.addStretch()
        return page

    def _build_macro_page(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setSpacing(12)

        # Left column: 8 onboard macro slots & settings
        left_box = QGroupBox("Macro slots")
        left_box.setFixedWidth(290)
        ll = QVBoxLayout(left_box)
        ll.setSpacing(10)

        self.macro_list = QListWidget()
        self.macro_list.currentRowChanged.connect(self._on_macro_slot_selected)
        ll.addWidget(self.macro_list, 1)

        ll.addWidget(QLabel("Macro Name:"))
        self.macro_name_edit = QLineEdit()
        self.macro_name_edit.editingFinished.connect(self._on_macro_meta_changed)
        ll.addWidget(self.macro_name_edit)

        ll.addWidget(QLabel("Trigger / Repeat Mode:"))
        self.macro_mode_combo = QComboBox()
        for rmode, rlabel in MACRO_REPEAT_MODES:
            self.macro_mode_combo.addItem(rlabel, rmode)
        self.macro_mode_combo.currentIndexChanged.connect(self._on_macro_meta_changed)
        ll.addWidget(self.macro_mode_combo)

        rep_row = QHBoxLayout()
        rep_row.addWidget(QLabel("Repeat Count:"))
        self.macro_repeat_spin = QSpinBox()
        self.macro_repeat_spin.setRange(1, 255)
        self.macro_repeat_spin.valueChanged.connect(self._on_macro_meta_changed)
        rep_row.addWidget(self.macro_repeat_spin)
        ll.addLayout(rep_row)

        self.upload_macro_btn = QPushButton("Save slot to mouse")
        self.upload_macro_btn.setObjectName("Primary")
        self.upload_macro_btn.clicked.connect(self._upload_current_macro)
        ll.addWidget(self.upload_macro_btn)

        layout.addWidget(left_box)

        # Right column: Macro Steps table & step builder
        right_box = QGroupBox("Steps")
        rl = QVBoxLayout(right_box)
        rl.setSpacing(10)

        self.macro_table = QTableWidget(0, 3)
        self.macro_table.setHorizontalHeaderLabels(["Action", "Key", "Delay After (ms)"])
        self.macro_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.macro_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.macro_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        rl.addWidget(self.macro_table, 1)

        add_bar = QHBoxLayout()
        add_bar.addWidget(QLabel("Key:"))
        self.step_key_combo = QComboBox()
        for kname, kcode in HID_KEYCODES.items():
            self.step_key_combo.addItem(kname, kcode)
        add_bar.addWidget(self.step_key_combo)

        add_bar.addWidget(QLabel("Delay:"))
        self.step_delay_spin = QSpinBox()
        self.step_delay_spin.setRange(1, 6000)
        self.step_delay_spin.setValue(25)
        self.step_delay_spin.setSuffix(" ms")
        add_bar.addWidget(self.step_delay_spin)

        tap_btn = QPushButton("Add key press")
        tap_btn.clicked.connect(self._add_macro_tap)
        add_bar.addWidget(tap_btn)

        down_btn = QPushButton("+ Down")
        down_btn.clicked.connect(lambda: self._add_macro_step(True))
        add_bar.addWidget(down_btn)

        up_btn = QPushButton("+ Up")
        up_btn.clicked.connect(lambda: self._add_macro_step(False))
        add_bar.addWidget(up_btn)
        rl.addLayout(add_bar)

        act_bar = QHBoxLayout()
        del_step_btn = QPushButton("Remove Selected Step")
        del_step_btn.clicked.connect(self._remove_macro_step)
        clear_steps_btn = QPushButton("Clear All Steps")
        clear_steps_btn.clicked.connect(self._clear_macro_steps)
        act_bar.addWidget(del_step_btn)
        act_bar.addWidget(clear_steps_btn)
        act_bar.addStretch()
        rl.addLayout(act_bar)

        layout.addWidget(right_box, 1)
        return page

    # --- Event Handlers & Helpers ---

    def _set_active_stage(self, stage: int) -> None:
        self.settings.active_dpi_stage = stage
        if not self.settings.dpi_enabled[stage - 1]:
            self.settings.dpi_enabled[stage - 1] = True
            self._loading_ui = True
            self.dpi_checks[stage - 1].setChecked(True)
            self._loading_ui = False
        self._on_ui_changed()

    def _on_dpi_enable_toggled(self) -> None:
        if self._loading_ui:
            return
        if not any(chk.isChecked() for chk in self.dpi_checks):
            idx = max(0, self.settings.active_dpi_stage - 1)
            self._loading_ui = True
            self.dpi_checks[idx].setChecked(True)
            self._loading_ui = False
            self.toast_lbl.setText("At least one DPI stage must stay enabled.")
        self._on_ui_changed()

    def _on_dpi_slider(self, val: int, spin: QSpinBox) -> None:
        snapped = _snap_dpi(val)
        if spin.value() != snapped:
            spin.blockSignals(True)
            spin.setValue(snapped)
            spin.blockSignals(False)
        self._on_ui_changed()

    def _on_dpi_spin(self, val: int, slider: QSlider) -> None:
        if slider.value() != val:
            slider.blockSignals(True)
            slider.setValue(val)
            slider.blockSignals(False)
        self._on_ui_changed()

    def _on_light_mode_changed(self) -> None:
        self._update_light_controls_state()
        self._on_ui_changed()

    def _update_light_controls_state(self) -> None:
        mode = int(self.light_mode_combo.currentData() or 0)
        is_on = mode != 0
        self.brightness_slider.setEnabled(mode in (1, 9))
        self.speed_slider.setEnabled(is_on and mode not in (1, 9))
        color_enabled = is_on and mode != 7
        self.light_color_btn.setEnabled(color_enabled)
        for sw in self.preset_swatches:
            sw.setEnabled(color_enabled)

    def _on_fire_delay_changed(self, val: int) -> None:
        if self._loading_ui:
            return
        snapped = max(10, min(250, round(val / 10) * 10))
        self._loading_ui = True
        self.fire_delay_spin.setValue(snapped)
        self.fire_slider.setValue(snapped // 10)
        self._loading_ui = False
        self.settings.fire_delay_ms = snapped
        self.fire_cps_lbl.setText(f"≈ {1000 // snapped} clicks/second")
        self._on_ui_changed()

    def _on_scroll_speed_changed(self, val: int) -> None:
        self.scroll_lbl.setText(f"{val}x")
        if self._loading_ui:
            return
        self.settings.scroll_multiplier = val
        self._on_ui_changed()

    def _on_button_combo_changed(self, slot: int) -> None:
        if self._loading_ui:
            return
        combo = self.button_combos[slot]
        new_bid = int(combo.currentData())

        # Left-Click safety guard: never let every button lose Left Click
        candidate = list(self.settings.buttons)
        candidate[slot] = new_bid
        if 1 not in candidate:
            QMessageBox.warning(
                self,
                "Left-Click Safety Guard",
                "At least one physical button must remain Left Click.\n"
                "Assign Left Click to another button first, then change this one.",
            )
            self._loading_ui = True
            prev_idx = combo.findData(1)
            if prev_idx >= 0:
                combo.setCurrentIndex(prev_idx)
            self._loading_ui = False
            return

        self.settings.buttons[slot] = new_bid
        if new_bid == 16 and slot not in self.settings.shortcuts:
            self.settings.shortcuts[slot] = (0x01, 0x06)  # default Ctrl+C
        elif new_bid == 17 and slot not in self.settings.button_macros:
            self.settings.button_macros[slot] = 0
        self._refresh_button_subcontrols(slot)
        self._on_ui_changed()

    def _configure_slot_shortcut(self, slot: int) -> None:
        mod_mask, hid_key = self.settings.shortcuts.get(slot, (0x01, 0x06))
        dlg = ShortcutDialog(mod_mask, hid_key, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.settings.shortcuts[slot] = dlg.value()
            self._refresh_button_subcontrols(slot)
            self._on_ui_changed()

    def _on_slot_macro_changed(self, slot: int) -> None:
        if self._loading_ui:
            return
        self.settings.button_macros[slot] = int(self.macro_slot_combos[slot].currentData())
        self._on_ui_changed()

    def _refresh_button_subcontrols(self, slot: int) -> None:
        bid = self.settings.buttons[slot]
        sc_btn = self.shortcut_btns[slot]
        mc_combo = self.macro_slot_combos[slot]
        if bid == 16:
            mod_mask, hid_key = self.settings.shortcuts.get(slot, (0x01, 0x06))
            sc_btn.setText(f"Shortcut: {format_shortcut(mod_mask, hid_key)}")
            sc_btn.setVisible(True)
            mc_combo.setVisible(False)
        elif bid == 17:
            sc_btn.setVisible(False)
            mc_slot = self.settings.button_macros.get(slot, 0)
            mc_combo.blockSignals(True)
            idx = mc_combo.findData(mc_slot)
            if idx >= 0:
                mc_combo.setCurrentIndex(idx)
            mc_combo.blockSignals(False)
            mc_combo.setVisible(True)
        else:
            sc_btn.setVisible(False)
            mc_combo.setVisible(False)

    # --- Macro Manager Handlers ---

    def _load_macros_to_ui(self) -> None:
        self._loading_ui = True
        self.macro_list.clear()
        for idx, m in enumerate(self.macros):
            self.macro_list.addItem(f"Slot {idx + 1}: {m.name} ({len(m.steps)} steps)")
        for mc_combo in self.macro_slot_combos.values():
            cur = mc_combo.currentData()
            mc_combo.blockSignals(True)
            mc_combo.clear()
            for idx, m in enumerate(self.macros):
                mc_combo.addItem(f"Slot {idx + 1}: {m.name}", idx)
            r_idx = mc_combo.findData(cur if cur is not None else 0)
            if r_idx >= 0:
                mc_combo.setCurrentIndex(r_idx)
            mc_combo.blockSignals(False)
        self.macro_list.setCurrentRow(self._current_macro_idx)
        self._loading_ui = False
        self._populate_macro_editor(self._current_macro_idx)

    def _on_macro_slot_selected(self, row: int) -> None:
        if row < 0 or row >= len(self.macros):
            return
        self._current_macro_idx = row
        self._populate_macro_editor(row)

    def _populate_macro_editor(self, idx: int) -> None:
        self._loading_ui = True
        m = self.macros[idx]
        self.macro_name_edit.setText(m.name)
        m_idx = self.macro_mode_combo.findData(m.repeat_mode)
        if m_idx >= 0:
            self.macro_mode_combo.setCurrentIndex(m_idx)
        self.macro_repeat_spin.setValue(m.repeat_count)

        self.macro_table.setRowCount(len(m.steps))
        for r, step in enumerate(m.steps):
            act = "Key Down ↓" if step.pressed else "Key Up ↑"
            kname = HID_KEYNAMES.get(step.keycode, f"0x{step.keycode:02X}")
            self.macro_table.setItem(r, 0, QTableWidgetItem(act))
            self.macro_table.setItem(r, 1, QTableWidgetItem(kname))
            self.macro_table.setItem(r, 2, QTableWidgetItem(f"{step.delay_ms} ms"))
        self._loading_ui = False

    def _save_macros_state(self) -> None:
        self.controller.save_macros(self.macros)
        self._load_macros_to_ui()

    def _on_macro_meta_changed(self) -> None:
        if self._loading_ui:
            return
        m = self.macros[self._current_macro_idx]
        m.name = self.macro_name_edit.text().strip() or f"Macro {self._current_macro_idx + 1}"
        m.repeat_mode = int(self.macro_mode_combo.currentData())
        m.repeat_count = self.macro_repeat_spin.value()
        self._save_macros_state()

    def _add_macro_tap(self) -> None:
        kcode = int(self.step_key_combo.currentData())
        delay = self.step_delay_spin.value()
        m = self.macros[self._current_macro_idx]
        if len(m.steps) + 2 > 49:
            QMessageBox.warning(self, "Macro Full", "Maksimal 49 event per slot macro hardware.")
            return
        m.steps.append(MacroStep(keycode=kcode, pressed=True, delay_ms=delay))
        m.steps.append(MacroStep(keycode=kcode, pressed=False, delay_ms=delay))
        self._save_macros_state()

    def _add_macro_step(self, pressed: bool) -> None:
        kcode = int(self.step_key_combo.currentData())
        delay = self.step_delay_spin.value()
        m = self.macros[self._current_macro_idx]
        if len(m.steps) + 1 > 49:
            QMessageBox.warning(self, "Macro Full", "Maksimal 49 event per slot macro hardware.")
            return
        m.steps.append(MacroStep(keycode=kcode, pressed=pressed, delay_ms=delay))
        self._save_macros_state()

    def _remove_macro_step(self) -> None:
        row = self.macro_table.currentRow()
        m = self.macros[self._current_macro_idx]
        if 0 <= row < len(m.steps):
            m.steps.pop(row)
            self._save_macros_state()

    def _clear_macro_steps(self) -> None:
        self.macros[self._current_macro_idx].steps.clear()
        self._save_macros_state()

    def _upload_current_macro(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        slot = self._current_macro_idx
        macro = MacroDef.from_dict(self.macros[slot].to_dict())
        if not macro.steps:
            QMessageBox.warning(
                self, "Empty Macro", "Add at least one key step before uploading to the mouse."
            )
            return
        self._set_busy(True, f"Uploading Macro Slot {slot + 1}...")
        self._worker = DeviceWorker(lambda: self.controller.upload_macro_to_device(slot, macro))
        self._worker.finished_ok.connect(
            lambda _r: (
                self._set_busy(False),
                self.toast_lbl.setText(
                    f"Macro Slot {slot + 1} ('{macro.name}') uploaded to mouse."
                ),
                QMessageBox.information(
                    self,
                    "Macro Uploaded",
                    f"Macro slot {slot + 1} ('{macro.name}') was saved to the mouse memory.",
                ),
            )
        )
        self._worker.failed.connect(
            lambda err: self._on_worker_error("Macro Upload Failed", err, False)
        )
        self._worker.start()

    # --- Status, Telemetry & Profiles ---

    def _set_dirty(self, dirty: bool) -> None:
        if dirty:
            self.dirty_lbl.setText("● Unsaved changes - click Apply to write to mouse")
            self.dirty_lbl.setStyleSheet("color:#f2c94c; font-weight:500;")
        else:
            self.dirty_lbl.setText("● All changes saved to mouse")
            self.dirty_lbl.setStyleSheet("color:#4cb782; font-weight:500;")

    def _set_status_badge(self, text: str, obj_name: str) -> None:
        self.status_lbl.setText(text)
        self.status_lbl.setObjectName(obj_name)
        self.status_lbl.style().unpolish(self.status_lbl)
        self.status_lbl.style().polish(self.status_lbl)

    def _refresh_device_status(self) -> None:
        info = self.controller.detect()
        if info is not None:
            self._set_status_badge(
                f"● Connected • {info.vendor_id:04x}:{info.product_id:04x}", "BadgeOnline"
            )
        else:
            self._set_status_badge("● Offline (Check USB / udev)", "BadgeOffline")

    def _poll_live_telemetry(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        events = self.controller.poll_telemetry()
        if not events:
            return
        changed_cfg = False
        for ev in events:
            if ev.charging is not None:
                self._charging = ev.charging
            if ev.battery_percent is not None:
                self._battery_pct = ev.battery_percent
            if (
                ev.active_dpi_stage is not None
                and ev.active_dpi_stage != self.settings.active_dpi_stage
            ):
                self.settings.active_dpi_stage = ev.active_dpi_stage
                changed_cfg = True
            if (
                ev.polling_rate_hz is not None
                and ev.polling_rate_hz != self.settings.polling_rate_hz
            ):
                self.settings.polling_rate_hz = ev.polling_rate_hz
                changed_cfg = True
            if ev.light_mode is not None and ev.light_mode != self.settings.light_mode:
                self.settings.light_mode = ev.light_mode
                changed_cfg = True

        if self._charging:
            pct_txt = f" {self._battery_pct}%" if self._battery_pct is not None else ""
            self.battery_lbl.setText(f"⚡ Charging{pct_txt}")
        elif self._battery_pct is not None:
            self.battery_lbl.setText(f"🔋 {self._battery_pct}%")

        if changed_cfg:
            self._load_settings_to_ui(self.settings)
            name = self.profile_combo.currentText()
            if name:
                self.controller.save_profile(name, self.settings)
            self.toast_lbl.setText("Live hardware button change detected from mouse.")

    def _refresh_profiles(self) -> None:
        self._loading_ui = True
        self.profile_combo.clear()
        self.profile_combo.addItems(self.controller.list_profiles())
        self._loading_ui = False
        if self.profile_combo.count() > 0:
            self.settings = self.controller.load_profile(self.profile_combo.currentText())

    def _on_profile_selected(self, name: str) -> None:
        if self._loading_ui or not name:
            return
        self.settings = self.controller.load_profile(name)
        self._load_settings_to_ui(self.settings)

    def _add_profile(self) -> None:
        name, ok = QInputDialog.getText(self, "New Profile", "Profile name:")
        if ok and name.strip():
            clean = name.strip()
            self.controller.save_profile(clean, self.settings)
            self._refresh_profiles()
            self.profile_combo.setCurrentText(clean)

    def _rename_profile(self) -> None:
        old = self.profile_combo.currentText()
        if not old:
            return
        new_name, ok = QInputDialog.getText(self, "Rename Profile", "New profile name:", text=old)
        if ok and new_name.strip() and new_name.strip() != old:
            clean = new_name.strip()
            self.controller.save_profile(clean, self.settings)
            self.controller.delete_profile(old)
            self._refresh_profiles()
            self.profile_combo.setCurrentText(clean)

    def _delete_profile(self) -> None:
        cur = self.profile_combo.currentText()
        if not cur:
            return
        if self.profile_combo.count() <= 1:
            QMessageBox.information(self, "Cannot Delete", "At least one profile must remain.")
            return
        ans = QMessageBox.question(self, "Delete Profile", f"Hapus profil '{cur}'?")
        if ans == QMessageBox.StandardButton.Yes:
            self.controller.delete_profile(cur)
            self._refresh_profiles()
            self._load_settings_to_ui(self.settings)

    def _import_profile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import Profile", "", "JSON (*.json)")
        if path:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            self.settings = G1Settings.from_dict(data)
            self._load_settings_to_ui(self.settings)
            self._on_ui_changed()

    def _export_profile(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Profile", "g11_profile.json", "JSON (*.json)"
        )
        if path:
            Path(path).write_text(json.dumps(self.settings.to_dict(), indent=2), encoding="utf-8")

    def _factory_reset_mouse(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        ans = QMessageBox.question(
            self,
            "Factory Reset FuryCube G1",
            "Restore all buttons, DPI, sensor and lighting settings on the mouse to factory defaults?",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True, "Factory resetting mouse...")
        self._worker = DeviceWorker(self.controller.factory_reset_device)
        self._worker.finished_ok.connect(self._on_factory_reset_done)
        self._worker.failed.connect(
            lambda err: self._on_worker_error("Factory Reset Failed", err, False)
        )
        self._worker.start()

    def _on_factory_reset_done(self, cfg: G1Settings) -> None:
        self._set_busy(False)
        self.settings = cfg
        self._load_settings_to_ui(cfg)
        name = self.profile_combo.currentText()
        if name:
            self.controller.save_profile(name, cfg)
        self.toast_lbl.setText("Factory reset applied to FuryCube G1.")
        QMessageBox.information(
            self, "Factory Reset Complete", "The mouse was restored to factory defaults."
        )

    def _restore_default_buttons(self) -> None:
        self.settings.buttons = list(DEFAULT_BUTTON_IDS)
        self.settings.fire_delay_ms = 20
        self.settings.shortcuts.clear()
        self.settings.button_macros.clear()
        self._load_settings_to_ui(self.settings)
        self._on_ui_changed()
        self.toast_lbl.setText("Default 9 buttons restored. Click Apply to write to mouse.")

    def _pick_dpi_color(self, idx: int) -> None:
        r, g, b = self.settings.dpi_colors[idx]
        c = QColorDialog.getColor(QColor(r, g, b), self, f"Stage {idx + 1} Color")
        if c.isValid():
            self.settings.dpi_colors[idx] = (c.red(), c.green(), c.blue())
            self._update_color_btn(self.dpi_color_btns[idx], self.settings.dpi_colors[idx])
            self._on_ui_changed()

    def _pick_light_color(self) -> None:
        r, g, b = self.settings.light_color
        c = QColorDialog.getColor(QColor(r, g, b), self, "Light RGB Color")
        if c.isValid():
            self._set_light_color((c.red(), c.green(), c.blue()))

    def _set_light_color(self, rgb: tuple[int, int, int]) -> None:
        self.settings.light_color = rgb
        self._update_color_btn(self.light_color_btn, rgb)
        self._on_ui_changed()

    @staticmethod
    def _update_color_btn(btn: QPushButton, rgb: tuple[int, int, int]) -> None:
        r, g, b = rgb
        fg = "#000000" if (r * 0.299 + g * 0.587 + b * 0.114) > 150 else "#ffffff"
        btn.setStyleSheet(f"background-color: rgb({r},{g},{b}); color: {fg}; border-radius: 6px;")

    def _load_settings_to_ui(self, cfg: G1Settings) -> None:
        self._loading_ui = True
        for i in range(8):
            self.dpi_checks[i].setChecked(cfg.dpi_enabled[i])
            self.dpi_sliders[i].setValue(cfg.dpi_stages[i])
            self.dpi_spins[i].setValue(cfg.dpi_stages[i])
            self._update_color_btn(self.dpi_color_btns[i], cfg.dpi_colors[i])
            self.stage_pills[i].setChecked(cfg.active_dpi_stage == i + 1)
            self.stage_pills[i].setText(f"S{i + 1}\n{cfg.dpi_stages[i]}")

        if cfg.polling_rate_hz in self.rate_btns:
            self.rate_btns[cfg.polling_rate_hz].setChecked(True)
        if cfg.lod_mm in self.lod_btns:
            self.lod_btns[cfg.lod_mm].setChecked(True)
        self.debounce_slider.setValue(max(2, min(25, cfg.debounce_ms // 2)))
        self.debounce_lbl.setText(f"{cfg.debounce_ms} ms")
        self.chk_motion_sync.setChecked(cfg.motion_sync)
        self.chk_angle_snap.setChecked(cfg.angle_snap)
        self.chk_ripple_control.setChecked(cfg.ripple_control)
        self.chk_move_wake.setChecked(cfg.move_wake)

        idx = self.light_mode_combo.findData(cfg.light_mode)
        if idx >= 0:
            self.light_mode_combo.setCurrentIndex(idx)
        self.brightness_slider.setValue(cfg.light_brightness)
        self.brightness_val.setText(str(cfg.light_brightness))
        self.speed_slider.setValue(cfg.light_speed)
        self.speed_val.setText(str(cfg.light_speed))
        self._update_color_btn(self.light_color_btn, cfg.light_color)
        self.light_sleep_spin.setValue(cfg.sleep_time_half_min * 0.5)
        self.sleep_spin.setValue(cfg.sleep_timer_min)
        self._update_light_controls_state()

        self.fire_delay_spin.setValue(cfg.fire_delay_ms)
        self.fire_slider.setValue(max(1, min(25, cfg.fire_delay_ms // 10)))
        self.fire_cps_lbl.setText(f"≈ {1000 // max(10, cfg.fire_delay_ms)} clicks/second")
        self.scroll_slider.setValue(cfg.scroll_multiplier)
        self.scroll_lbl.setText(f"{cfg.scroll_multiplier}x")
        for slot, combo in self.button_combos.items():
            bidx = combo.findData(cfg.buttons[slot])
            if bidx >= 0:
                combo.setCurrentIndex(bidx)
            self._refresh_button_subcontrols(slot)

        self._loading_ui = False
        self._update_summary()
        self._set_dirty(False)

    def _on_ui_changed(self) -> None:
        if self._loading_ui:
            return
        for i in range(8):
            self.settings.dpi_enabled[i] = self.dpi_checks[i].isChecked()
            self.settings.dpi_stages[i] = self.dpi_spins[i].value()
            self.stage_pills[i].setText(f"S{i + 1}\n{self.settings.dpi_stages[i]}")
            self.stage_pills[i].setChecked(self.settings.active_dpi_stage == i + 1)

        checked_rate = self.rate_group.checkedId()
        if checked_rate > 0:
            self.settings.polling_rate_hz = checked_rate
        checked_lod = self.lod_group.checkedId()
        if checked_lod in (1, 2):
            self.settings.lod_mm = checked_lod
        self.settings.debounce_ms = self.debounce_slider.value() * 2
        self.settings.motion_sync = self.chk_motion_sync.isChecked()
        self.settings.angle_snap = self.chk_angle_snap.isChecked()
        self.settings.ripple_control = self.chk_ripple_control.isChecked()
        self.settings.move_wake = self.chk_move_wake.isChecked()

        self.settings.light_mode = int(self.light_mode_combo.currentData())
        self.settings.light_brightness = self.brightness_slider.value()
        self.settings.light_speed = self.speed_slider.value()
        self.settings.sleep_time_half_min = max(
            1, min(60, round(self.light_sleep_spin.value() * 2))
        )
        self.settings.sleep_timer_min = self.sleep_spin.value()
        self.settings.fire_delay_ms = self.fire_delay_spin.value()
        self.settings.scroll_multiplier = self.scroll_slider.value()

        for slot, combo in self.button_combos.items():
            self.settings.buttons[slot] = int(combo.currentData())

        name = self.profile_combo.currentText()
        if name:
            self.controller.save_profile(name, self.settings)
        self._update_summary()
        self._set_dirty(True)

    def _select_slot(self, slot: int) -> None:
        self.diagram.set_selected(slot)
        self.slot_stack.setCurrentIndex(self._slot_index[slot])
        row = [s for s, _l in PRIMARY_BUTTON_SLOTS].index(slot)
        if self.slot_list.currentRow() != row:
            self.slot_list.blockSignals(True)
            self.slot_list.setCurrentRow(row)
            self.slot_list.blockSignals(False)

    def _refresh_diagram(self) -> None:
        if not hasattr(self, "diagram"):
            return
        acts = {
            slot: BUTTON_ACTIONS.get(self.settings.buttons[slot], ("?",))[0]
            for slot in MouseDiagram.SPOTS
        }
        self.diagram.set_actions(acts)
        cur = self.slot_list.currentRow()
        self.slot_list.blockSignals(True)
        self.slot_list.clear()
        for i, (slot, lbl) in enumerate(PRIMARY_BUTTON_SLOTS, 1):
            self.slot_list.addItem(f"{i}.  {lbl}   \u2192   {acts[slot]}")
        self.slot_list.setCurrentRow(max(0, cur))
        self.slot_list.blockSignals(False)

    def _update_summary(self) -> None:
        self._refresh_diagram()
        st = self.settings.active_dpi_stage
        dpi = self.settings.dpi_stages[st - 1]
        mode = LIGHT_MODES.get(self.settings.light_mode, "Unknown")
        idle_min = self.settings.sleep_time_half_min * 0.5
        self.summary_lbl.setText(
            f"<b>Active DPI:</b> Stage {st} ({dpi} DPI)<br>"
            f"<b>Polling Rate:</b> {self.settings.polling_rate_hz} Hz<br>"
            f"<b>LOD / Debounce:</b> {self.settings.lod_mm} mm / {self.settings.debounce_ms} ms<br>"
            f"<b>Lighting:</b> {mode}<br>"
            f"<b>Sleep:</b> {idle_min:.1f}m / Deep {self.settings.sleep_timer_min}m"
        )

    def _set_busy(self, busy: bool, label: str = "") -> None:
        self.sync_btn.setEnabled(not busy)
        self.apply_btn.setEnabled(not busy)
        self.factory_btn.setEnabled(not busy)
        self.upload_macro_btn.setEnabled(not busy)
        if busy:
            self._set_status_badge(f"● {label}", "BadgeBusy")
        else:
            self._refresh_device_status()

    def _sync_from_device(self, silent: bool = False) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        base_snapshot = G1Settings.from_dict(self.settings.to_dict())
        self._set_busy(True, "Syncing from mouse...")
        self._worker = DeviceWorker(lambda: self.controller.read_from_device(base_snapshot))
        self._worker.finished_ok.connect(lambda cfg: self._on_sync_done(cfg, silent))
        self._worker.failed.connect(lambda err: self._on_worker_error("Sync Failed", err, silent))
        self._worker.start()

    def _on_sync_done(self, cfg: G1Settings, silent: bool) -> None:
        self._set_busy(False)
        self.settings = cfg
        self._load_settings_to_ui(cfg)
        name = self.profile_combo.currentText()
        if name:
            self.controller.save_profile(name, cfg)
        self.toast_lbl.setText("Synced active settings from FuryCube G1.")
        if not silent:
            QMessageBox.information(
                self, "Sync Complete", "The active configuration was read from the FuryCube G1."
            )

    def _apply_to_device(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        snapshot = G1Settings.from_dict(self.settings.to_dict())
        self._set_busy(True, "Applying to mouse...")

        def _do_apply() -> bool:
            from ..input_daemon import start_daemon

            self.controller.apply_to_device(snapshot)
            return start_daemon(
                snapshot.scroll_multiplier, snapshot.fire_delay_ms if snapshot.soft_fire else 0
            )

        self._worker = DeviceWorker(_do_apply)
        self._worker.finished_ok.connect(self._on_apply_done)
        self._worker.failed.connect(lambda err: self._on_worker_error("Apply Failed", err, False))
        self._worker.start()

    def _on_apply_done(self, scroll_ok: object) -> None:
        self._set_busy(False)
        mult = self.settings.scroll_multiplier
        if mult > 1 and not scroll_ok:
            self.scroll_status_lbl.setText(
                "The scroll/fire helper failed to start (check the udev rule and /dev/uinput)."
            )
        else:
            self.scroll_status_lbl.setText(
                f"Scroll boost {'aktif x' + str(mult) if mult > 1 else 'mati (normal)'}"
            )
        self.toast_lbl.setText("Settings applied to FuryCube G1.")
        self._set_dirty(False)
        self.dirty_lbl.setText("✓ Saved to mouse")

    def _on_worker_error(self, title: str, err: str, silent: bool) -> None:
        self._set_busy(False)
        self.toast_lbl.setText(err)
        if not silent:
            QMessageBox.warning(self, title, err)


def main(argv: list[str] | None = None) -> int:
    app = QApplication(argv if argv is not None else sys.argv)
    app.setStyleSheet(PRO_STYLESHEET)
    win = FuryCubeHubWindow()
    win.show()
    return app.exec()
