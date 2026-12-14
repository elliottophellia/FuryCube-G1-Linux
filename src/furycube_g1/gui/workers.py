"""Background worker threads for the FuryCube Hub GUI."""

from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal


class DeviceWorker(QThread):
    finished_ok = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, fn):
        super().__init__()
        self._fn = fn

    def run(self) -> None:
        try:
            res = self._fn()
            self.finished_ok.emit(res)
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
