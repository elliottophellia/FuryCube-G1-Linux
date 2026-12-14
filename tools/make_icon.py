"""Render the square application icon (flat, original artwork).

Usage: ``PYTHONPATH=src python3 tools/make_icon.py``
"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent

from PyQt6.QtCore import QRectF, Qt  # noqa: E402
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPen  # noqa: E402

app = QGuiApplication(sys.argv)
SIZE = 512
img = QImage(SIZE, SIZE, QImage.Format.Format_ARGB32)
img.fill(Qt.GlobalColor.transparent)
p = QPainter(img)
p.setRenderHint(QPainter.RenderHint.Antialiasing)
p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

p.setPen(Qt.PenStyle.NoPen)
p.setBrush(QColor("#0f1012"))
p.drawRoundedRect(QRectF(8, 8, SIZE - 16, SIZE - 16), 96, 96)
p.setPen(QPen(QColor("#5e6ad2"), 14))
p.setBrush(Qt.BrushStyle.NoBrush)
p.drawRoundedRect(QRectF(120, 70, 272, 372), 136, 136)  # mouse outline
p.drawLine(256, 70, 256, 210)  # button split
p.drawLine(120, 240, 392, 240)
p.setPen(QColor("#f7f8f8"))
font = QFont("DejaVu Sans")
font.setPixelSize(88)
font.setWeight(QFont.Weight.Bold)
p.setFont(font)
p.drawText(QRectF(120, 280, 272, 110), Qt.AlignmentFlag.AlignCenter, "G11")
p.end()

for target in (ROOT / "src/furycube_g1/assets/icon.png", ROOT / "packaging/furycube-g1.png"):
    img.save(str(target))
    print(target)
