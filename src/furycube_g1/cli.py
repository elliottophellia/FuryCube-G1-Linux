"""Command line interface (``furycube-g1``).

Sub-commands::

    status     print the configuration currently stored in the mouse
    set        change DPI, report rate, LOD, debounce, lighting mode or fire speed
    reset      restore factory defaults
    scroll     start/stop/restore the background helper (scroll speed + auto-click)
    probe      list hidraw nodes and their report descriptors
    monitor    dump raw input reports from a hidraw node

The GUI is a separate entry point: ``furycube-g1-hub``.
"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .controller import G1Controller
from .hid.descriptor import hexdump
from .protocol import BUTTON_ACTIONS, LIGHT_MODES

#: (hardware slot, label) for the nine physical controls, in display order.
_SLOT_NAMES: list[tuple[int, str]] = [
    (0, "Left Click"),
    (1, "Right Click"),
    (2, "Middle Click"),
    (7, "Forward (Side 1)"),
    (6, "Backward (Side 2)"),
    (3, "DPI Button"),
    (4, "Fire Button"),
    (16, "Scroll Up"),
    (17, "Scroll Down"),
]


def _print_device(info, show_raw: bool) -> None:
    print("=" * 72)
    print(f"{info.path}   [{info.bus}]   {info.vendor_id:04x}:{info.product_id:04x}")
    print(f"  name : {info.name}")
    if info.phys:
        print(f"  phys : {info.phys}")
    if info.is_ble_g11:
        print("  note : Bluetooth LE mode reports a placeholder Microsoft VID/PID")

    for col in info.descriptor.collections:
        mark = "  <-- vendor-defined" if col.vendor else ""
        print(f"  collection: {col}{mark}")

    for kind in ("feature", "output", "input"):
        for rep in info.descriptor.by_kind(kind):
            mark = "  <-- configuration channel" if kind == "feature" else ""
            print(f"  {kind:<7} report_id=0x{rep.report_id:02X} len={rep.length}{mark}")

    if show_raw:
        print(f"  report descriptor ({len(info.descriptor.raw)} bytes):")
        print(hexdump(info.descriptor.raw, indent="    "))


def cmd_probe(args) -> int:
    """List hidraw nodes (G1 only unless ``--all``)."""
    from .hid.device import IS_LINUX, enumerate_devices

    if not IS_LINUX:
        print("probe needs Linux (/dev/hidraw*).", file=sys.stderr)
        return 2

    devices = enumerate_devices(only_g11=not args.all)
    if not devices:
        print(
            "No G1 detected.\n"
            "Plug in the dongle, check `ls -l /dev/hidraw*`, and install the udev rule\n"
            "(sudo ./packaging/install.sh) if the nodes are not readable.",
            file=sys.stderr,
        )
        return 1

    for info in devices:
        _print_device(info, args.raw)

    config = [d for d in devices if d.descriptor.by_kind("feature")]
    print("=" * 72)
    if config:
        print("Nodes with feature reports (configuration channel candidates):")
        for info in config:
            longest = max(r.length for r in info.descriptor.by_kind("feature"))
            print(f"  {info.path}  longest feature report = {longest} bytes")
    else:
        print("No feature reports found on the readable nodes.")
    return 0


def cmd_status(_args) -> int:
    """Print the live configuration read back from the mouse."""
    from .hid.device import HidError

    ctrl = G1Controller()
    info = ctrl.detect()
    if info is None:
        print("error: FuryCube G1 not detected.", file=sys.stderr)
        return 1
    try:
        cfg = ctrl.read_from_device()
    except HidError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(
        f"Device         : {info.name} ({info.vendor_id:04x}:{info.product_id:04x}) @ {info.path}"
    )
    print(f"Report rate    : {cfg.polling_rate_hz} Hz")
    print(
        f"Active DPI     : stage {cfg.active_dpi_stage} ({cfg.dpi_stages[cfg.active_dpi_stage - 1]} DPI)"
    )
    stages = ", ".join(
        f"S{i + 1}:{dpi}{'' if on else '(off)'}"
        for i, (dpi, on) in enumerate(zip(cfg.dpi_stages, cfg.dpi_enabled, strict=True))
    )
    print(f"DPI stages     : {stages}")
    print(
        f"Sensor         : LOD={cfg.lod_mm}mm  motion-sync={cfg.motion_sync}  "
        f"angle-snap={cfg.angle_snap}  ripple={cfg.ripple_control}  debounce={cfg.debounce_ms}ms"
    )
    mode = LIGHT_MODES.get(cfg.light_mode, str(cfg.light_mode))
    print(
        f"Lighting       : {mode} (mode {cfg.light_mode})  rgb={cfg.light_color}  "
        f"brightness={cfg.light_brightness}  speed={cfg.light_speed}"
    )
    print(
        f"Sleep timers   : dim after {cfg.sleep_time_half_min * 0.5:.1f} min, deep sleep after {cfg.sleep_timer_min} min"
    )
    print("Buttons        :")
    for slot, label in _SLOT_NAMES:
        bid = cfg.buttons[slot]
        name = BUTTON_ACTIONS.get(bid, ("Unknown", 0, 0, 0))[0]
        extra = f" ({cfg.fire_delay_ms} ms)" if bid == 10 else ""
        print(f"  slot {slot:2d} ({label:<17}) -> [{bid:2d}] {name}{extra}")
    return 0


def cmd_reset(_args) -> int:
    """Restore factory defaults on the mouse and in the Default profile."""
    from .hid.device import HidError

    ctrl = G1Controller()
    try:
        cfg = ctrl.factory_reset_device()
        ctrl.save_profile("Default", cfg)
    except HidError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print("The mouse was restored to factory defaults (buttons, scroll, DPI, sensor, lighting).")
    return 0


def cmd_set(args) -> int:
    """Change individual settings and write them to the mouse."""
    from .hid.device import HidError
    from .input_daemon import start_daemon

    ctrl = G1Controller()
    try:
        cfg = ctrl.read_from_device(ctrl.load_profile("Default"))
    except HidError:
        cfg = ctrl.load_profile("Default")

    if args.rate is not None:
        cfg.polling_rate_hz = args.rate
    if args.stage is not None:
        cfg.active_dpi_stage = max(1, min(8, args.stage))
        cfg.dpi_enabled[cfg.active_dpi_stage - 1] = True
    if args.dpi is not None:
        idx = cfg.active_dpi_stage - 1
        cfg.dpi_stages[idx] = max(50, min(22000, args.dpi))
        cfg.dpi_enabled[idx] = True
    if args.lod is not None:
        cfg.lod_mm = args.lod
    if args.debounce is not None:
        cfg.debounce_ms = max(4, min(50, args.debounce))
    if args.light_mode is not None:
        cfg.light_mode = max(0, min(11, args.light_mode))
    if args.fire_delay is not None:
        cfg.fire_delay_ms = max(10, min(250, round(args.fire_delay / 10) * 10))
        args.include_buttons = True

    try:
        ctrl.apply_to_device(cfg, include_buttons=args.include_buttons)
        ctrl.save_profile("Default", cfg)
        start_daemon(cfg.scroll_multiplier, cfg.fire_delay_ms if cfg.soft_fire else 0)
    except HidError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print("Settings written to the FuryCube G1.")
    return 0


def cmd_scrolld(args) -> int:
    """Run the helper in the foreground (internal; used by ``scroll start``)."""
    from .input_daemon import run_daemon

    return run_daemon(args.multiplier, args.node, args.fire_ms)


def cmd_scroll(args) -> int:
    """Control the background helper."""
    from .input_daemon import daemon_pid, restore_daemon, start_daemon, stop_daemon

    if args.action == "stop":
        stop_daemon()
        print("Helper stopped.")
        return 0
    if args.action == "status":
        pid = daemon_pid()
        print(f"Helper: {'running (pid ' + str(pid) + ')' if pid else 'stopped'}")
        return 0
    if args.action == "restore":
        return 0 if restore_daemon() else 1
    ok = start_daemon(args.multiplier, args.fire_ms)
    state = "running" if ok else "FAILED (check udev rule and /dev/uinput)"
    print(f"Helper (scroll x{args.multiplier}, fire {args.fire_ms} ms): {state}")
    return 0 if ok else 1


def cmd_monitor(args) -> int:
    """Dump raw reports from one hidraw node until interrupted."""
    import select

    from .hid.device import IS_LINUX, HidDevice, HidError

    if not IS_LINUX:
        print("monitor needs Linux.", file=sys.stderr)
        return 2

    try:
        with HidDevice(args.device) as dev:
            print(f"Reading {args.device}, press Ctrl+C to stop")
            while True:
                ready, _, _ = select.select([dev], [], [], 1.0)
                if not ready:
                    continue
                data = dev.read(64)
                if data:
                    print(" ".join(f"{b:02X}" for b in data))
    except HidError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print()
        return 0


def cmd_serve(args) -> int:
    """Start the HTTP/UDP companion bridge for the Android app."""
    from .bridge import serve_forever

    return serve_forever(
        host=args.host,
        port=args.port,
        discovery_port=args.discovery_port,
        pin=args.pin,
    )


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser."""
    parser = argparse.ArgumentParser(
        prog="furycube-g1",
        description="Open-source configuration tool for the FuryCube G1 gaming mouse.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("status", help="print the configuration stored in the mouse")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("reset", help="restore factory defaults")
    p.set_defaults(func=cmd_reset)

    p = sub.add_parser("set", help="change DPI, report rate, LOD, debounce, lighting or fire speed")
    p.add_argument("--dpi", type=int, help="DPI of the active stage (50..22000)")
    p.add_argument("--stage", type=int, choices=range(1, 9), help="active DPI stage (1..8)")
    p.add_argument("--rate", type=int, choices=[125, 250, 500, 1000], help="report rate in Hz")
    p.add_argument("--lod", type=int, choices=[1, 2], help="lift-off distance in mm")
    p.add_argument("--debounce", type=int, help="button debounce (4..50 ms)")
    p.add_argument("--light-mode", type=int, choices=range(0, 12), help="lighting effect (0..11)")
    p.add_argument(
        "--fire-delay", type=int, help="time between auto-clicks (10..250 ms, lower = faster)"
    )
    p.add_argument("--include-buttons", action="store_true", help="also rewrite the button table")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser(
        "scroll", help="control the helper (scroll speed multiplier and fire auto-click)"
    )
    p.add_argument("action", choices=["start", "stop", "status", "restore"])
    p.add_argument("--multiplier", type=int, default=3, help="scroll multiplier 1..10 (start)")
    p.add_argument(
        "--fire-ms", type=int, default=0, help="auto-click interval in ms, 0 = off (start)"
    )
    p.set_defaults(func=cmd_scroll)

    p = sub.add_parser("scrolld", help=argparse.SUPPRESS)
    p.add_argument("--multiplier", type=int, default=3)
    p.add_argument("--node", help="evdev node, auto-detected by default")
    p.add_argument("--fire-ms", type=int, default=0)
    p.set_defaults(func=cmd_scrolld)

    p = sub.add_parser("probe", help="list hidraw nodes and report descriptors")
    p.add_argument("--all", action="store_true", help="show every device, not only the G1")
    p.add_argument("--raw", action="store_true", help="include the raw report descriptor")
    p.set_defaults(func=cmd_probe)

    p = sub.add_parser("monitor", help="dump raw input reports from a hidraw node")
    p.add_argument("device", help="e.g. /dev/hidraw3")
    p.set_defaults(func=cmd_monitor)

    p = sub.add_parser("serve", help="run the LAN HTTP/UDP bridge for the Android companion app")
    p.add_argument("--host", default="0.0.0.0", help="bind address (default 0.0.0.0)")
    p.add_argument("--port", type=int, default=8765, help="HTTP port (default 8765)")
    p.add_argument(
        "--discovery-port", type=int, default=8766, help="UDP discovery port (default 8766)"
    )
    p.add_argument("--pin", default=None, help="optional PIN required in X-Bridge-Pin header")
    p.set_defaults(func=cmd_serve)

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point of the ``furycube-g1`` command."""
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
