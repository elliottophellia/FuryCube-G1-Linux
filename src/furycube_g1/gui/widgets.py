"""Reusable widgets and UI constants for the FuryCube Hub GUI."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QEvent, QObject, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QAbstractSlider,
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from ..protocol import HID_KEYCODES, HID_KEYNAMES

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

# The 9 physical G1 controls and their hardware slot indices:
# 0=Left(1), 1=Right(2), 2=Middle(3), 7=Forward(4), 6=Backward(5),
# 3=DPI Cycle(6), 4=Fire(10), 16=Scroll Up(11), 17=Scroll Down(12)
PRIMARY_BUTTON_SLOTS: list[tuple[int, str]] = [
    (0, "Left Click"),
    (1, "Right Click"),
    (2, "Middle Click (wheel press)"),
    (7, "Forward (side button)"),
    (6, "Backward (side button)"),
    (3, "DPI button"),
    (4, "Fire button"),
    (16, "Scroll Up (wheel)"),
    (17, "Scroll Down (wheel)"),
]

POLLING_SUBTITLES = {
    125: "125 Hz\nBattery saver",
    250: "250 Hz\nOffice",
    500: "500 Hz\nGaming",
    1000: "1000 Hz\nSmoothest",
}

PRESET_COLORS = [
    (0, 210, 255),
    (255, 60, 60),
    (40, 230, 120),
    (175, 80, 255),
    (255, 140, 0),
    (255, 255, 255),
]

MACRO_REPEAT_MODES: list[tuple[int, str]] = [
    (1, "Repeat N Times"),
    (2, "Hold Until Released"),
    (3, "Toggle On / Off"),
]


def format_shortcut(mod_mask: int, hid_key: int) -> str:
    parts: list[str] = []
    if mod_mask & 0x01:
        parts.append("Ctrl")
    if mod_mask & 0x02:
        parts.append("Shift")
    if mod_mask & 0x04:
        parts.append("Alt")
    if mod_mask & 0x08:
        parts.append("Super")
    parts.append(HID_KEYNAMES.get(hid_key, f"0x{hid_key:02X}"))
    return "+".join(parts)


class ShortcutDialog(QDialog):
    """Dialog to pick a modifier + USB HID key combination for a keyboard-shortcut button."""

    def __init__(self, mod_mask: int = 0x01, hid_key: int = 0x06, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Custom Keyboard Shortcut")
        self.setMinimumWidth(360)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        mod_box = QGroupBox("Modifiers")
        mg = QGridLayout(mod_box)
        self.chk_ctrl = QCheckBox("Ctrl")
        self.chk_shift = QCheckBox("Shift")
        self.chk_alt = QCheckBox("Alt")
        self.chk_super = QCheckBox("Super / Win")
        self.chk_ctrl.setChecked(bool(mod_mask & 0x01))
        self.chk_shift.setChecked(bool(mod_mask & 0x02))
        self.chk_alt.setChecked(bool(mod_mask & 0x04))
        self.chk_super.setChecked(bool(mod_mask & 0x08))
        mg.addWidget(self.chk_ctrl, 0, 0)
        mg.addWidget(self.chk_shift, 0, 1)
        mg.addWidget(self.chk_alt, 1, 0)
        mg.addWidget(self.chk_super, 1, 1)
        layout.addWidget(mod_box)

        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("Key:"))
        self.key_combo = QComboBox()
        for kname, kcode in HID_KEYCODES.items():
            self.key_combo.addItem(kname, kcode)
        idx = self.key_combo.findData(hid_key)
        if idx >= 0:
            self.key_combo.setCurrentIndex(idx)
        key_row.addWidget(self.key_combo, 1)
        layout.addLayout(key_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def value(self) -> tuple[int, int]:
        mask = 0
        if self.chk_ctrl.isChecked():
            mask |= 0x01
        if self.chk_shift.isChecked():
            mask |= 0x02
        if self.chk_alt.isChecked():
            mask |= 0x04
        if self.chk_super.isChecked():
            mask |= 0x08
        return mask, int(self.key_combo.currentData())


class MouseDiagram(QWidget):
    """G1 photo with numbered, clickable button hotspots (flat style)."""

    slotClicked = pyqtSignal(int)

    # slot -> (nomor, nama, posisi pada gambar 400x240)
    SPOTS: dict[int, tuple[int, str, tuple[float, float]]] = {
        0: (1, "Left Click", (156, 150)),
        1: (2, "Right Click", (48, 113)),
        2: (3, "Middle Click", (112, 100)),
        7: (4, "Forward", (275, 118)),
        6: (5, "Backward", (315, 92)),
        3: (6, "DPI Button", (240, 188)),
        4: (7, "Fire Button", (205, 62)),
        16: (8, "Scroll Up", (150, 78)),
        17: (9, "Scroll Down", (86, 128)),
    }

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setMinimumSize(480, 300)
        self.setMouseTracking(True)
        self.pix = QPixmap(str(ASSETS_DIR / "g11_mouse_clean.png"))
        self.actions: dict[int, str] = {}
        self.selected = 0
        self._hover: int | None = None

    def set_actions(self, actions: dict[int, str]) -> None:
        self.actions = actions
        self.update()

    def set_selected(self, slot: int) -> None:
        self.selected = slot
        self.update()

    def _geom(self) -> tuple[QRectF, float]:
        w, h = float(self.width()), float(self.height())
        sc = min(w / 400.0, (h - 36.0) / 240.0)
        pw, ph = 400.0 * sc, 240.0 * sc
        return QRectF((w - pw) / 2, 8.0, pw, ph), sc

    def _dot(self, slot: int) -> QPointF:
        rect, sc = self._geom()
        _n, _name, (x, y) = self.SPOTS[slot]
        return QPointF(rect.left() + x * sc, rect.top() + y * sc)

    def paintEvent(self, _ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect, _sc = self._geom()
        if not self.pix.isNull():
            p.drawPixmap(rect.toRect(), self.pix)
        for slot, (num, _name, _pos) in self.SPOTS.items():
            c = self._dot(slot)
            sel = slot == self.selected
            hov = slot == self._hover
            r = 13.0 if (sel or hov) else 11.5
            p.setPen(QPen(QColor("#ffffff") if sel else QColor("#c8ccd2"), 2))
            p.setBrush(
                QColor("#5e6ad2") if sel else (QColor("#2a2c31") if hov else QColor("#141516"))
            )
            p.drawEllipse(c, r, r)
            f = p.font()
            f.setPointSizeF(9.5)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#ffffff"))
            p.drawText(
                QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), Qt.AlignmentFlag.AlignCenter, str(num)
            )
        # caption for the selected button
        if self.selected in self.SPOTS:
            num, name, _ = self.SPOTS[self.selected]
            f = p.font()
            f.setPointSizeF(11)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#f7f8f8"))
            p.drawText(
                QRectF(0, self.height() - 30, self.width(), 24),
                Qt.AlignmentFlag.AlignCenter,
                f"{num}. {name}  \u2192  {self.actions.get(self.selected, '')}",
            )
        p.end()

    def _slot_at(self, pos: QPointF) -> int | None:
        for slot in self.SPOTS:
            d = self._dot(slot)
            if (d.x() - pos.x()) ** 2 + (d.y() - pos.y()) ** 2 <= 16**2:
                return slot
        return None

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        h = self._slot_at(ev.position())
        if h != self._hover:
            self._hover = h
            self.setCursor(
                Qt.CursorShape.PointingHandCursor if h is not None else Qt.CursorShape.ArrowCursor
            )
            self.update()

    def leaveEvent(self, _ev) -> None:  # noqa: N802
        self._hover = None
        self.update()

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        slot = self._slot_at(ev.position())
        if slot is not None:
            self.selected = slot
            self.slotClicked.emit(slot)
            self.update()


class WheelGuard(QObject):
    """Stop the mouse wheel from silently changing settings while the page scrolls.

    Sliders, spin boxes and combo boxes react to the wheel even when they are not
    focused, so scrolling a long page over them would change a setting by accident
    (which is then written to the mouse). The guard ignores wheel events on unfocused
    inputs and lets the enclosing scroll area handle them instead.
    """

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.Wheel and isinstance(obj, QWidget) and not obj.hasFocus():
            event.ignore()
            return True
        return False

    def protect(self, root: QWidget) -> None:
        """Install the guard on every slider, spin box and combo box below ``root``."""
        for kind in (QAbstractSlider, QAbstractSpinBox, QComboBox):
            for child in root.findChildren(kind):
                child.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                child.installEventFilter(self)
