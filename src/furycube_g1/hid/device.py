"""Akses hidraw di Linux lewat ioctl, tanpa dependensi eksternal.

Semua ioctl di sini dipanggil langsung ke kernel, jadi modul ini hanya jalan di
Linux. Impor tetap berhasil di OS lain agar bagian parser bisa diuji.
"""

from __future__ import annotations

import glob
import os
import struct
import sys
from dataclasses import dataclass

from .. import PRODUCT_ID_WIRED, PRODUCT_IDS, VENDOR_ID
from ..protocol.tables import CONFIG_USAGE, CONFIG_USAGE_PAGE
from .descriptor import Descriptor, parse

IS_LINUX = sys.platform.startswith("linux")

if IS_LINUX:
    import fcntl
else:  # pragma: no cover - keeps the import working on non-Linux hosts
    fcntl = None

_IOC_WRITE, _IOC_READ = 1, 2
_MAX_DESC = 4096


def _ioc(direction: int, type_ch: str, nr: int, size: int) -> int:
    return (direction << 30) | (size << 16) | (ord(type_ch) << 8) | nr


HIDIOCGRDESCSIZE = _ioc(_IOC_READ, "H", 0x01, 4)
HIDIOCGRDESC = _ioc(_IOC_READ, "H", 0x02, 4 + _MAX_DESC)
HIDIOCGRAWINFO = _ioc(_IOC_READ, "H", 0x03, 8)
HIDIOCGRAWNAME = _ioc(_IOC_READ, "H", 0x04, 256)
HIDIOCGRAWPHYS = _ioc(_IOC_READ, "H", 0x05, 256)


def _iocsfeature(size: int) -> int:
    return _ioc(_IOC_WRITE | _IOC_READ, "H", 0x06, size)


def _iocgfeature(size: int) -> int:
    return _ioc(_IOC_WRITE | _IOC_READ, "H", 0x07, size)


BUS_NAMES = {0x01: "PCI", 0x03: "USB", 0x05: "Bluetooth", 0x06: "Virtual", 0x18: "I2C"}


class HidError(RuntimeError):
    pass


@dataclass
class DeviceInfo:
    path: str
    bustype: int
    vendor_id: int
    product_id: int
    name: str
    phys: str
    descriptor: Descriptor

    @property
    def bus(self) -> str:
        return BUS_NAMES.get(self.bustype, f"0x{self.bustype:02X}")

    @property
    def ids(self) -> tuple[int, int]:
        return (self.vendor_id, self.product_id)

    @property
    def is_g1(self) -> bool:
        """A G1 in wired mode or its 2.4 GHz receiver."""
        return self.vendor_id == VENDOR_ID and self.product_id in PRODUCT_IDS

    def __str__(self) -> str:
        return f"{self.path} [{self.bus}] {self.vendor_id:04x}:{self.product_id:04x} {self.name}"


class HidDevice:
    """hidraw wrapper. Opened read-write only when writing is required."""

    def __init__(self, path: str, writable: bool = False):
        if not IS_LINUX:
            raise HidError("hidraw access is only available on Linux")
        self.path = path
        flags = (os.O_RDWR if writable else os.O_RDONLY) | os.O_NONBLOCK
        try:
            self._fd = os.open(path, flags)
        except PermissionError as exc:
            raise HidError(
                f"{path}: permission denied. Install the udev rule 99-furycube-g1.rules "
                "and replug the dongle, or run with sudo."
            ) from exc
        except OSError as exc:
            raise HidError(f"{path}: {exc.strerror}") from exc

    def close(self) -> None:
        if getattr(self, "_fd", None) is not None:
            os.close(self._fd)
            self._fd = None

    def __enter__(self) -> HidDevice:
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def fileno(self) -> int:
        """File descriptor, so the device can be passed straight to select/poll."""
        if self._fd is None:
            raise HidError(f"{self.path}: device is already closed")
        return self._fd

    def raw_info(self) -> tuple[int, int, int]:
        buf = fcntl.ioctl(self._fd, HIDIOCGRAWINFO, bytes(8))
        bustype, vendor, product = struct.unpack("ihh", buf)
        return bustype, vendor & 0xFFFF, product & 0xFFFF

    def _string(self, request: int) -> str:
        buf = fcntl.ioctl(self._fd, request, bytes(256))
        return buf.split(b"\x00", 1)[0].decode("utf-8", "replace")

    def name(self) -> str:
        return self._string(HIDIOCGRAWNAME)

    def phys(self) -> str:
        try:
            return self._string(HIDIOCGRAWPHYS)
        except OSError:
            return ""

    def descriptor_bytes(self) -> bytes:
        size_buf = bytearray(4)
        fcntl.ioctl(self._fd, HIDIOCGRDESCSIZE, size_buf)
        size = struct.unpack("i", size_buf)[0]
        size = min(size, _MAX_DESC)
        buf = bytearray(4 + _MAX_DESC)
        struct.pack_into("i", buf, 0, size)
        fcntl.ioctl(self._fd, HIDIOCGRDESC, buf)
        return bytes(buf[4 : 4 + size])

    def info(self) -> DeviceInfo:
        bustype, vid, pid = self.raw_info()
        return DeviceInfo(
            path=self.path,
            bustype=bustype,
            vendor_id=vid,
            product_id=pid,
            name=self.name(),
            phys=self.phys(),
            descriptor=parse(self.descriptor_bytes()),
        )

    def get_feature(self, report_id: int, length: int) -> bytes:
        """Read a feature report. The first buffer byte must hold the report ID."""
        buf = bytearray(length)
        buf[0] = report_id
        fcntl.ioctl(self._fd, _iocgfeature(length), buf)
        return bytes(buf)

    def set_feature(self, payload: bytes) -> int:
        """Send a feature report. payload[0] must be the report ID."""
        if not payload:
            raise ValueError("payload kosong")
        return fcntl.ioctl(self._fd, _iocsfeature(len(payload)), bytearray(payload))

    def write_report(self, report_id: int, frame: bytes) -> int:
        """Send an output report: the report id first, then the data bytes."""
        return os.write(self._fd, bytes([report_id & 0xFF]) + bytes(frame))

    def write(self, payload: bytes) -> int:
        return os.write(self._fd, payload)

    def read(self, length: int = 64) -> bytes:
        try:
            return os.read(self._fd, length)
        except BlockingIOError:
            return b""


def enumerate_devices(only_g1: bool = True) -> list[DeviceInfo]:
    """Collect info for every hidraw node that can be opened."""
    found = []
    for path in sorted(glob.glob("/dev/hidraw*"), key=_hidraw_sort_key):
        try:
            with HidDevice(path) as dev:
                info = dev.info()
        except (HidError, OSError):
            continue
        if not only_g1 or info.is_g1:
            found.append(info)
    return found


def _hidraw_sort_key(path: str):
    digits = "".join(ch for ch in os.path.basename(path) if ch.isdigit())
    return int(digits) if digits else 0


def find_config_interface() -> DeviceInfo | None:
    """Find the hidraw node that carries the G1 configuration channel.

    The configuration channel is the 64-byte output report (id 4) of the
    vendor collection on usage page ``0xFF1C``, usage ``0x0092`` — interface 1
    of the wired mouse and of the 2.4 GHz receiver.
    """
    matches = []
    for info in enumerate_devices():
        if not info.descriptor.has_collection(CONFIG_USAGE_PAGE, CONFIG_USAGE):
            continue
        if any(r.length >= 64 for r in info.descriptor.by_kind("output")):
            matches.append(info)
    if not matches:
        return None

    # Both the cable and the receiver can carry the channel; the wired
    # identity is lossless and answers instantly, so prefer it.
    matches.sort(key=lambda d: 0 if d.product_id == PRODUCT_ID_WIRED else 1)
    return matches[0]
