"""Render ``docs/android-mockup.png`` from live Android 13 emulator screenshots.

Usage: ``PYTHONPATH=src python3 tools/make_android_mockup.py``  (or ``make mockup``).
"""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent

from PyQt6.QtCore import QRectF, Qt  # noqa: E402
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])

SHOTS = [
    ("Buttons", ROOT / "docs/screenshots/android_buttons.png"),
    ("Dashboard & Connect", ROOT / "docs/screenshots/android_home.png"),
    ("RGB & Power", ROOT / "docs/screenshots/android_rgb.png"),
]

W, H = 2200, 1420
canvas = QImage(W, H, QImage.Format.Format_ARGB32)
canvas.fill(QColor("#f3f0ea"))

p = QPainter(canvas)
p.setRenderHint(QPainter.RenderHint.Antialiasing)
p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

INK, ACCENT, MUTED = QColor("#25272b"), QColor("#5e6ad2"), QColor("#7a7e86")

# --- Headline ---
f1 = QFont("Liberation Sans")
f1.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 6)
f1.setPixelSize(40)
f1.setWeight(QFont.Weight.DemiBold)
p.setFont(f1)
p.setPen(INK)
x0, base = 150, 145
p.drawText(x0, base, "ANDROID COMPANION")
w1 = p.fontMetrics().horizontalAdvance("ANDROID COMPANION") + 38

f2 = QFont("FreeSerif")
f2.setPixelSize(102)
f2.setItalic(True)
p.setFont(f2)
p.setPen(ACCENT)
p.drawText(x0 + w1, base + 8, "FuryCube G1")
w2 = p.fontMetrics().horizontalAdvance("FuryCube G1")

f3 = QFont("Liberation Sans")
f3.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 4)
f3.setPixelSize(24)
f3.setWeight(QFont.Weight.Medium)
p.setFont(f3)
p.setPen(MUTED)
sub_txt = "BLUETOOTH LE  •  USB-OTG  •  LINUX BRIDGE"
p.drawText(x0, base + 64, sub_txt)
sw_txt = p.fontMetrics().horizontalAdvance(sub_txt)
p.setPen(QPen(QColor("#c9c5bc"), 2))
p.drawLine(x0 + sw_txt + 28, base + 56, max(x0 + sw_txt + 120, x0 + w1 + w2), base + 56)


def draw_phone(title: str, img_path: Path, cx: float, top_y: float, scr_w: float) -> None:
    src = QImage(str(img_path))
    if src.isNull():
        return
    scr_h = scr_w * (src.height() / max(1, src.width()))
    bezel = 16.0
    frame = 6.0
    outer = QRectF(
        cx - scr_w / 2 - bezel - frame,
        top_y,
        scr_w + (bezel + frame) * 2,
        scr_h + (bezel + frame) * 2,
    )
    bez = outer.adjusted(frame, frame, -frame, -frame)
    screen = bez.adjusted(bezel, bezel, -bezel, -bezel)

    # Outer aluminium frame (flat)
    p.setPen(QPen(QColor("#b8bcc4"), 2))
    p.setBrush(QColor("#d4d6dc"))
    p.drawRoundedRect(outer, 50, 50)

    # Dark bezel
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#111215"))
    p.drawRoundedRect(bez, 44, 44)

    # Clipped screenshot inside screen rounded rect
    clip = QPainterPath()
    clip.addRoundedRect(screen, 32, 32)
    p.save()
    p.setClipPath(clip)
    p.drawImage(screen, src)
    p.restore()

    # Subtle punch-hole camera
    p.setBrush(QColor("#1b1c20"))
    p.drawEllipse(QRectF(cx - 7, screen.top() + 10, 14, 14))

    # Caption underneath
    fc = QFont("Liberation Sans")
    fc.setPixelSize(24)
    fc.setWeight(QFont.Weight.DemiBold)
    p.setFont(fc)
    p.setPen(INK)
    p.drawText(
        QRectF(outer.left(), outer.bottom() + 18, outer.width(), 36),
        Qt.AlignmentFlag.AlignCenter,
        title,
    )


# Draw 3 phones: Left (Buttons), Right (RGB), Center Hero (Home)
draw_phone(SHOTS[0][0], SHOTS[0][1], cx=460, top_y=310, scr_w=410)
draw_phone(SHOTS[2][0], SHOTS[2][1], cx=1740, top_y=310, scr_w=410)
draw_phone(SHOTS[1][0], SHOTS[1][1], cx=1100, top_y=250, scr_w=475)

p.end()

out = ROOT / "docs/android-mockup.png"
canvas.save(str(out))
print(out)
