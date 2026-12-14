"""Flat dark theme for the FuryCube Hub GUI.

The palette below documents the colours used throughout :data:`PRO_STYLESHEET`.
The stylesheet text itself is kept verbatim (hex literals inline) so the look never drifts.
"""

from __future__ import annotations

BG = "#0f1012"  # window background
SURFACE = "#141516"  # cards, group boxes, bottom bar
BORDER = "#23252a"  # hairline borders and separators
TEXT = "#f7f8f8"  # primary text
MUTED = "#8a8f98"  # secondary text, hints
ACCENT = "#5e6ad2"  # selection and primary actions
SUCCESS = "#4cb782"  # online / saved
DANGER = "#eb5757"  # offline / errors
WARNING = "#f2c94c"  # busy / unsaved changes

PRO_STYLESHEET = """
/* Flat dark theme: no gradients, no shadows. Accent #5e6ad2 only for selection/primary. */
QMainWindow, QWidget, QDialog { background-color: #0f1012; color: #f7f8f8;
    font-family: "Inter", "Segoe UI", "Noto Sans", sans-serif; font-size: 13px; }
QLabel { background: transparent; }
QFrame#TopBar { background-color: #0f1012; border: none; border-bottom: 1px solid #23252a; border-radius: 0; }
QFrame#Sidebar { background-color: #0f1012; border: none; border-right: 1px solid #23252a; border-radius: 0; }
QFrame#BottomBar { background-color: #141516; border: 1px solid #23252a; border-radius: 10px; }
QFrame#Card { background-color: #141516; border: 1px solid #23252a; border-radius: 10px; }
QGroupBox { background-color: #141516; border: 1px solid #23252a; border-radius: 10px;
    margin-top: 24px; padding: 20px 18px 16px 18px; font-size: 14px; font-weight: 600; color: #f7f8f8; }
QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; left: 4px; top: 0px; padding: 0 2px; }
QLabel#PageTitle { font-size: 22px; font-weight: 600; }
QLabel#PageSub { color: #8a8f98; font-size: 13px; }
QLabel#Hint { color: #8a8f98; font-size: 12px; }
QLabel#Value { color: #f7f8f8; font-size: 14px; font-weight: 600; }
QPushButton { background-color: #1c1c1f; border: 1px solid #2a2c31; border-radius: 6px;
    padding: 7px 14px; color: #f7f8f8; font-weight: 500; }
QPushButton:hover { background-color: #232326; border-color: #34363c; }
QPushButton:disabled { background-color: #141516; border-color: #1c1e22; color: #5a5e66; }
QPushButton#Primary { background-color: #5e6ad2; border: 1px solid #5e6ad2; color: #ffffff; font-weight: 600; padding: 8px 22px; }
QPushButton#Primary:hover { background-color: #6c78e0; }
QPushButton#Primary:disabled { background-color: #2a2d52; border-color: #2a2d52; color: #8a8f98; }
QPushButton#Ghost { background-color: transparent; border: 1px solid #2a2c31; color: #c8ccd2; }
QPushButton#Ghost:hover { background-color: #1c1c1f; }
QPushButton#navButton { background-color: transparent; border: none; border-radius: 6px;
    color: #8b8f96; font-weight: 600; padding: 7px 14px; }
QPushButton#navButton:hover { color: #f7f8f8; }
QPushButton#navButton:checked { background-color: #232326; color: #f7f8f8; }
QPushButton#NavBtn { text-align: left; padding: 9px 12px; border: none; background-color: transparent;
    color: #8a8f98; border-radius: 6px; font-size: 13px; font-weight: 500; }
QPushButton#NavBtn:hover { background-color: #1c1c1f; color: #f7f8f8; }
QPushButton#NavBtn:checked { background-color: #1c1c1f; color: #f7f8f8; font-weight: 600; }
QPushButton#Segment, QPushButton#StagePill { background-color: #141516; border: 1px solid #2a2c31;
    border-radius: 6px; padding: 10px 8px; color: #c8ccd2; font-weight: 500; }
QPushButton#Segment:hover, QPushButton#StagePill:hover { background-color: #1c1c1f; }
QPushButton#Segment:checked, QPushButton#StagePill:checked { background-color: #1d2040; border: 1px solid #5e6ad2; color: #ffffff; font-weight: 600; }
QPushButton#Swatch { border: 2px solid #2a2c31; border-radius: 13px; padding: 0; }
QPushButton#Swatch:hover { border-color: #f7f8f8; }
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QListWidget, QTableWidget { background-color: #0f1012;
    border: 1px solid #2a2c31; border-radius: 6px; padding: 6px 10px; color: #f7f8f8; selection-background-color: #1d2040; }
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover { border-color: #34363c; }
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QLineEdit:focus { border-color: #5e6ad2; }
QComboBox QAbstractItemView { background-color: #141516; border: 1px solid #2a2c31; selection-background-color: #1d2040; color: #f7f8f8; }
QHeaderView::section { background-color: #141516; color: #8a8f98; border: none; border-bottom: 1px solid #23252a; padding: 6px; font-weight: 600; }
QTableWidget { gridline-color: #23252a; }
QSlider::groove:horizontal { height: 4px; background: #2a2c31; border-radius: 2px; }
QSlider::sub-page:horizontal { background: #5e6ad2; border-radius: 2px; }
QSlider::handle:horizontal { background: #f7f8f8; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }
QSlider::handle:horizontal:disabled { background: #5a5e66; }
QSlider::sub-page:horizontal:disabled { background: #2a2c31; }
QCheckBox { spacing: 8px; color: #f7f8f8; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #34363c; border-radius: 4px; background: #0f1012; }
QCheckBox::indicator:checked { background: #5e6ad2; border-color: #5e6ad2; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #2a2c31; border-radius: 5px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QMenu { background-color: #141516; border: 1px solid #2a2c31; padding: 4px; color: #f7f8f8; }
QMenu::item { padding: 7px 18px; border-radius: 4px; }
QMenu::item:selected { background-color: #1d2040; }
QMenu::separator { height: 1px; background: #23252a; margin: 4px 6px; }
QToolTip { background-color: #1c1c1f; color: #f7f8f8; border: 1px solid #2a2c31; padding: 4px 8px; }
QLabel#BadgeOnline { background-color: transparent; color: #4cb782; font-weight: 600; }
QLabel#BadgeOffline { background-color: transparent; color: #eb5757; font-weight: 600; }
QLabel#BadgeBusy { background-color: transparent; color: #f2c94c; font-weight: 600; }
QLabel#BadgeBattery { color: #c8ccd2; font-weight: 500; }
"""
