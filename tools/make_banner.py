"""Render ``docs/banner.png`` from a real screenshot of the GUI.

Usage: ``PYTHONPATH=src python3 tools/make_banner.py``  (or ``make banner``).
"""

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import QRectF, Qt  # noqa: E402
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPen  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from furycube_g1.controller import G1Controller  # noqa: E402
from furycube_g1.gui import FuryCubeHubWindow  # noqa: E402
from furycube_g1.gui.theme import PRO_STYLESHEET  # noqa: E402

app = QApplication([])
app.setStyleSheet(PRO_STYLESHEET)
win = FuryCubeHubWindow(G1Controller(Path(tempfile.mkdtemp())), auto_sync=False)
win.resize(1120, 720)
win.show()
win.key_combo.setCurrentIndex(0)
app.processEvents()
shot = win.grab().toImage()

W, H = 2000, 1700
img = QImage(W, H, QImage.Format.Format_ARGB32)
img.fill(QColor("#f3f0ea"))
p = QPainter(img)
p.setRenderHint(QPainter.RenderHint.Antialiasing)
p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

INK, ACCENT, MUTED = QColor("#25272b"), QColor("#5e6ad2"), QColor("#7a7e86")


def spaced(font: QFont, px: float) -> QFont:
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, px)
    return font


# --- Headline: spaced caps sans + italic serif accent ---
f1 = spaced(QFont("Liberation Sans"), 6)
f1.setPixelSize(50)
f1.setWeight(QFont.Weight.Medium)
p.setFont(f1)
p.setPen(INK)
x0, base = 160, 200
p.drawText(x0, base, "REVERSE ENGINEERING")
w1 = p.fontMetrics().horizontalAdvance("REVERSE ENGINEERING") + 44

f2 = QFont("FreeSerif")
f2.setPixelSize(122)
f2.setItalic(True)
p.setFont(f2)
p.setPen(ACCENT)
p.drawText(x0 + w1, base + 8, "FuryCube G1")
w2 = p.fontMetrics().horizontalAdvance("FuryCube G1")

# Small "LINUX" label with a hairline rule
f3 = spaced(QFont("Liberation Sans"), 14)
f3.setPixelSize(30)
f3.setWeight(QFont.Weight.DemiBold)
p.setFont(f3)
p.setPen(MUTED)
p.drawText(x0, base + 80, "LINUX")
lw = p.fontMetrics().horizontalAdvance("LINUX")
p.setPen(QPen(QColor("#c9c5bc"), 2))
p.drawLine(x0 + lw + 28, base + 70, x0 + w1 + w2, base + 70)

# --- Flat laptop mock-up (light aluminium frame so it stays visible) ---
sw, sh = 1600, 1029
lid = QRectF((W - sw) / 2 - 36, 340, sw + 72, sh + 62)
p.setPen(Qt.PenStyle.NoPen)
p.setBrush(QColor("#b9bdc4"))
p.drawRoundedRect(lid, 40, 40)  # aluminium body
bez = lid.adjusted(12, 12, -12, -12)
p.setBrush(QColor("#0c0d0f"))
p.drawRoundedRect(bez, 30, 30)  # black bezel
screen = QRectF(bez.left() + 24, bez.top() + 36, sw, sh)
p.drawImage(screen, shot)
p.setBrush(QColor("#2a2c30"))
p.drawEllipse(QRectF(lid.center().x() - 6, bez.top() + 12, 12, 12))  # camera
base_r = QRectF(lid.left() - 110, lid.bottom(), lid.width() + 220, 40)
p.setBrush(QColor("#dcdee2"))
p.drawRoundedRect(base_r, 20, 20)
p.setBrush(QColor("#a9adb4"))
p.drawRoundedRect(QRectF(W / 2 - 150, base_r.top(), 300, 16), 8, 8)

# --- Tagline ---
f4 = QFont("FreeSerif")
f4.setPixelSize(46)
f4.setItalic(True)
p.setFont(f4)
p.setPen(MUTED)
p.drawText(
    QRectF(0, base_r.bottom() + 40, W, 70),
    Qt.AlignmentFlag.AlignHCenter,
    "Every byte decoded. Every button yours.",
)
p.end()

out = ROOT / "docs" / "banner.png"
img.save(str(out))
print(out)
