"""Pengatur kecepatan scroll G11 (software, via evdev grab + uinput).

Firmware G11 tidak punya register kecepatan scroll (tidak ada di FURYCUBE.exe),
jadi kecepatan scroll dikalikan di sisi host: daemon ini meng-grab node evdev
mouse G11, meneruskan semua event ke perangkat uinput virtual, dan mengalikan
event roda (REL_WHEEL / REL_WHEEL_HI_RES / REL_HWHEEL*).
"""

from __future__ import annotations

import fcntl
import os
import signal
import struct
import sys
import time
from pathlib import Path

EV_SYN, EV_KEY, EV_REL = 0x00, 0x01, 0x02
REL_HWHEEL, REL_WHEEL, REL_WHEEL_HI_RES, REL_HWHEEL_HI_RES = 0x06, 0x08, 0x0B, 0x0C
WHEEL_CODES = {REL_WHEEL, REL_WHEEL_HI_RES}

VENDOR_ID = "1d57"
EVENT_FMT = "llHHi"
EVENT_SIZE = struct.calcsize(EVENT_FMT)

# ioctl
_IOC_WRITE, _IOC_READ = 1, 2


def _ioc(d: int, t: int, nr: int, size: int) -> int:
    return (d << 30) | (size << 16) | (t << 8) | nr


EVIOCGRAB = _ioc(_IOC_WRITE, ord("E"), 0x90, 4)
UI_SET_EVBIT = _ioc(_IOC_WRITE, ord("U"), 100, 4)
UI_SET_KEYBIT = _ioc(_IOC_WRITE, ord("U"), 101, 4)
UI_SET_RELBIT = _ioc(_IOC_WRITE, ord("U"), 102, 4)
UI_DEV_SETUP = _ioc(_IOC_WRITE, ord("U"), 3, 92)
UI_DEV_CREATE = _ioc(0, ord("U"), 1, 0)
UI_DEV_DESTROY = _ioc(0, ord("U"), 2, 0)


def _eviocgbit(ev: int, length: int) -> int:
    return _ioc(_IOC_READ, ord("E"), 0x20 + ev, length)


RUN_DIR = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
PID_FILE = RUN_DIR / "furycube-g1-scroll.pid"


def find_mouse_event_node() -> str | None:
    """Return the evdev node of the G11 pointer (the one with a scroll wheel)."""
    for ev in sorted(Path("/sys/class/input").glob("event*")):
        dev = ev / "device"
        try:
            name = (dev / "name").read_text().strip()
            vid = (dev / "id" / "vendor").read_text().strip().lower()
            rel = int((dev / "capabilities" / "rel").read_text().strip().split()[-1] or "0", 16)
        except (OSError, ValueError):
            continue
        if vid == VENDOR_ID and "G11" in name and rel & (1 << REL_WHEEL) and "boost" not in name:
            return f"/dev/input/{ev.name}"
    return None


def _bits(fd: int, ev: int, nbytes: int) -> list[int]:
    buf = bytearray(nbytes)
    try:
        fcntl.ioctl(fd, _eviocgbit(ev, nbytes), buf)
    except OSError:
        return []
    return [i * 8 + b for i, byte in enumerate(buf) for b in range(8) if byte & (1 << b)]


KEY_F24 = 194
BTN_LEFT = 0x110


def find_fire_nodes() -> list[str]:
    out = []
    for ev in sorted(Path("/sys/class/input").glob("event*")):
        dev = ev / "device"
        try:
            vid = (dev / "id" / "vendor").read_text().strip().lower()
            name = (dev / "name").read_text().strip()
            words = (dev / "capabilities" / "key").read_text().split()
            val = int("".join(w.zfill(16) for w in words), 16)
        except (OSError, ValueError):
            continue
        if vid == VENDOR_ID and "boost" not in name.lower() and val & (1 << KEY_F24):
            out.append(f"/dev/input/{ev.name}")
    return out


def run_daemon(multiplier: int, node: str | None = None, fire_ms: int = 0) -> int:
    multiplier = max(1, min(20, int(multiplier)))
    node = node or find_mouse_event_node()
    if node is None:
        print("error: G11 evdev node not found.", file=sys.stderr)
        return 1
    try:
        src = os.open(node, os.O_RDWR)
    except OSError as exc:
        print(
            f"error: cannot open {node}: {exc.strerror} (install the udev rule: sudo ./packaging/install.sh)",
            file=sys.stderr,
        )
        return 1
    try:
        dst = os.open("/dev/uinput", os.O_WRONLY)
    except OSError as exc:
        print(f"error: cannot open /dev/uinput: {exc.strerror}", file=sys.stderr)
        return 1

    fire_fds: list[int] = []
    if fire_ms > 0:
        for n in find_fire_nodes():
            if n == node:
                continue
            try:
                fire_fds.append(os.open(n, os.O_RDONLY | os.O_NONBLOCK))
            except OSError:
                pass
    keys = _bits(src, EV_KEY, 96)
    rels = _bits(src, EV_REL, 4)
    fcntl.ioctl(dst, UI_SET_EVBIT, EV_KEY)
    fcntl.ioctl(dst, UI_SET_EVBIT, EV_REL)
    keys = sorted(set(keys) | {BTN_LEFT})
    for k in keys:
        fcntl.ioctl(dst, UI_SET_KEYBIT, k)
    for r in rels:
        fcntl.ioctl(dst, UI_SET_RELBIT, r)
    # struct uinput_setup: input_id(4*u16) + name[80] + ff_effects_max(u32)
    setup = struct.pack("<HHHH80sI", 0x03, int(VENDOR_ID, 16), 0xFA60, 1, b"G11 Scroll Boost", 0)
    fcntl.ioctl(dst, UI_DEV_SETUP, setup)
    fcntl.ioctl(dst, UI_DEV_CREATE)
    time.sleep(0.2)

    PID_FILE.write_text(str(os.getpid()))
    running = True

    def _stop(*_a) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    fcntl.ioctl(src, EVIOCGRAB, struct.pack("i", 1))
    try:
        import select

        firing = False
        down = False
        nxt = 0.0
        half = max(0.002, fire_ms / 2000.0)

        def emit(code: int, val: int) -> None:
            os.write(
                dst,
                struct.pack(EVENT_FMT, 0, 0, EV_KEY, code, val)
                + struct.pack(EVENT_FMT, 0, 0, EV_SYN, 0, 0),
            )

        while running:
            now = time.monotonic()
            timeout = max(0.0, nxt - now) if firing else 0.5
            r, _, _ = select.select([src, *fire_fds], [], [], timeout)
            for fd in r:
                try:
                    data = os.read(fd, EVENT_SIZE * 64)
                except BlockingIOError:
                    continue
                if fd == src:
                    out = bytearray()
                    for off in range(0, len(data) - EVENT_SIZE + 1, EVENT_SIZE):
                        sec, usec, etype, code, value = struct.unpack_from(EVENT_FMT, data, off)
                        if etype == EV_REL and code in WHEEL_CODES:
                            value *= multiplier
                        out += struct.pack(EVENT_FMT, sec, usec, etype, code, value)
                    os.write(dst, bytes(out))
                else:
                    for off in range(0, len(data) - EVENT_SIZE + 1, EVENT_SIZE):
                        _s, _u, etype, code, value = struct.unpack_from(EVENT_FMT, data, off)
                        if etype == EV_KEY and code == KEY_F24:
                            if value == 1 and not firing:
                                firing, nxt = True, time.monotonic()
                            elif value == 0:
                                firing = False
                                if down:
                                    emit(BTN_LEFT, 0)
                                    down = False
            if firing and time.monotonic() >= nxt:
                down = not down
                emit(BTN_LEFT, 1 if down else 0)
                nxt = time.monotonic() + half
        if down:
            emit(BTN_LEFT, 0)
    finally:
        try:
            fcntl.ioctl(src, EVIOCGRAB, struct.pack("i", 0))
        except OSError:
            pass
        try:
            fcntl.ioctl(dst, UI_DEV_DESTROY)
        except OSError:
            pass
        os.close(src)
        os.close(dst)
        PID_FILE.unlink(missing_ok=True)
    return 0


def daemon_pid() -> int | None:
    try:
        pid = int(PID_FILE.read_text().strip())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def stop_daemon() -> bool:
    pid = daemon_pid()
    if pid is None:
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    for _ in range(30):
        if daemon_pid() is None:
            break
        time.sleep(0.1)
    return True


def start_daemon(multiplier: int, fire_ms: int = 0) -> bool:
    """(Re)start the helper in the background, detached from the GUI. Stops it when nothing is enabled."""
    import json
    import subprocess

    cfgp = Path.home() / ".config" / "furycube-g1" / "daemon.json"
    cfgp.parent.mkdir(parents=True, exist_ok=True)
    cfgp.write_text(json.dumps({"multiplier": int(multiplier), "fire_ms": int(fire_ms)}))
    stop_daemon()
    if multiplier <= 1 and fire_ms <= 0:
        return True
    pkg_root = str(Path(__file__).resolve().parent.parent)
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{pkg_root}{os.pathsep}{existing_pp}" if existing_pp else pkg_root
    subprocess.Popen(
        [
            sys.executable,
            "-m",
            "furycube_g1",
            "scrolld",
            "--multiplier",
            str(int(multiplier)),
            "--fire-ms",
            str(int(fire_ms)),
        ],
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    for _ in range(20):
        time.sleep(0.15)
        if daemon_pid() is not None:
            return True
    return False


def restore_daemon() -> bool:
    """Start the helper with the last saved settings (used by the login autostart entry)."""
    import json

    cfgp = Path.home() / ".config" / "furycube-g1" / "daemon.json"
    try:
        d = json.loads(cfgp.read_text())
    except (OSError, ValueError):
        return False
    if daemon_pid() is not None:
        return True
    return start_daemon(int(d.get("multiplier", 1)), int(d.get("fire_ms", 0)))
