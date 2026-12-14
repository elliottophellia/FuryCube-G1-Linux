"""Render one PNG per GUI page into ``docs/screenshots/`` (headless).

Usage: ``PYTHONPATH=src python3 tools/make_screenshots.py``  (or ``make screenshots``).
"""

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtWidgets import QApplication  # noqa: E402

from furycube_g1.controller import G1Controller  # noqa: E402
from furycube_g1.gui import FuryCubeHubWindow  # noqa: E402
from furycube_g1.gui.theme import PRO_STYLESHEET  # noqa: E402

PAGES = ["buttons", "dpi", "performance", "lighting", "macros"]

app = QApplication([])
app.setStyleSheet(PRO_STYLESHEET)
win = FuryCubeHubWindow(G1Controller(Path(tempfile.mkdtemp())), auto_sync=False)
win.resize(1180, 780)
win.show()
out = ROOT / "docs" / "screenshots"
out.mkdir(parents=True, exist_ok=True)
for index, name in enumerate(PAGES):
    win.pages.setCurrentIndex(index)
    win.nav_group.button(index).setChecked(True)
    app.processEvents()
    win.grab().save(str(out / f"{name}.png"))
    print(out / f"{name}.png")
