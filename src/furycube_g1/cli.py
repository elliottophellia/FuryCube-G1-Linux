"""Command line interface (``furycube-g1``).

Sub-commands::

    status     print the configuration currently stored in the mouse
    set        change DPI, report rate, LOD, debounce or sleep timers
    reset      restore factory defaults
    scroll     start/stop/restore the background helper (scroll speed + auto-click)
    probe      list hidraw nodes and their report descriptors
    monitor    dump raw input reports from a hidraw node
    serve      run the LAN HTTP/UDP bridge for the Android companion app

The GUI is a separate entry point: ``furycube-g1-hub``.
"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .controller import G1Controller
from .hid.descriptor import hexdump
from .protocol import G1Settings

__all__ = ["build_parser", "main"]


def _print_device(info, show_raw: bool) -> None:
    print("=" * 72)
    print(f"{info.path}   [{info.bus}]   {info.vendor_id:04x}:{info.product_id:04x}")
    print(f"  name : {info.name}")
    if info.phys:
        print(f"  phys : {info.phys}")

    for col in info.descriptor.collections:
        mark = "  <-- configuration channel" if col.vendor else ""
        print(f"  collection: {col}{mark}")

    for kind in ("output", "feature", "input"):
        for rep in info.descriptor.by_kind(kind):
            print(f"  {kind:<7} report_id=0x{rep.report_id:02X} len={rep.length}")

    if show_raw:
        print(f"  report descriptor ({len(info.descriptor.raw)} bytes):")
        print(hexdump(info.descriptor.raw, indent="    "))


def cmd_probe(args) -> int:
    """List hidraw nodes (G1 only unless --all) and print their descriptors."""
    from .hid.device import enumerate_devices

    devices = enumerate_devices(only_g1=not args.all)
    if not devices:
        print("No FuryCube G1 detected.", file=sys.stderr)
        return 1
    for info in devices:
        _print_device(info, args.raw)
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
        header = ctrl.read_header()
        cfg = ctrl.read_from_device()
    except HidError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    link = "wired" if ctrl.link.wired else "2.4 GHz dongle"
    version = b""
    try:
        version = ctrl.read_firmware_version()
    except HidError:
        pass

    print(
        f"Device         : {info.name} ({info.vendor_id:04x}:{info.product_id:04x}) @ {info.path}"
    )
    print(f"Link           : {link}")
    if version:
        print(f"Firmware       : {version[1]:02x}.{version[2]:02x}.{version[3]:02x}")
    state = "configured" if header["configured"] else "unconfigured (factory state)"
    print(f"Config memory  : {state}")
    if version and not header["configured"]:
        print("  The mouse responds but holds no saved profile; the vendor app")
        print("  behaves the same way until a profile is written to it.")
    print(f"Report rate    : {cfg.polling_rate_hz} Hz")
    active = cfg.dpi_stages[cfg.active_stage]
    print(f"Active DPI     : stage {cfg.active_stage + 1} ({active.x} x {active.y})")
    stages = ", ".join(
        f"S{i + 1}:{s.x}x{s.y}{'' if s.enabled else ' (off)'}" for i, s in enumerate(cfg.dpi_stages)
    )
    print(f"DPI stages     : {stages}")
    print(
        f"Sensor         : LOD={cfg.lod_mm} mm  ripple={cfg.ripple_control}  "
        f"linear-calibration={cfg.linear_calibration}  debounce={cfg.debounce_ms} ms"
    )
    print(
        f"Sleep timers   : 2.4G {cfg.sleep_24g_idle_min}/{cfg.sleep_24g_deep_min} min, "
        f"BLE {cfg.sleep_ble_idle_min}/{cfg.sleep_ble_deep_min} min"
    )
    print(f"Macros         : {len(cfg.macros)} (device slots: {ctrl.link.macro_slots})")
    ctrl.close()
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
    finally:
        ctrl.close()
    print("The mouse was restored to factory defaults (DPI, sensor, timers).")
    return 0


def cmd_set(args) -> int:
    """Change individual settings and write them to the mouse."""
    from .hid.device import HidError
    from .input_daemon import start_daemon

    ctrl = G1Controller()
    try:
        base = ctrl.load_profile("Default")
    except FileNotFoundError:
        base = G1Settings.default()
    try:
        cfg = ctrl.read_from_device(base)
    except HidError:
        cfg = base

    if args.rate is not None:
        cfg.polling_rate_hz = args.rate
    if args.stage is not None:
        cfg.active_stage = max(0, min(len(cfg.dpi_stages) - 1, args.stage - 1))
    if args.dpi is not None:
        idx = cfg.active_stage
        stage = cfg.dpi_stages[idx]
        cfg.dpi_stages[idx] = type(stage)(x=args.dpi, y=args.dpi, enabled=stage.enabled)
    if args.lod is not None:
        cfg.lod_mm = args.lod
    if args.debounce is not None:
        cfg.debounce_ms = args.debounce
    if args.sleep_24g is not None:
        cfg.sleep_24g_deep_min = args.sleep_24g
    if args.sleep_ble is not None:
        cfg.sleep_ble_deep_min = args.sleep_ble
    if args.ripple is not None:
        cfg.ripple_control = args.ripple
    if args.linear is not None:
        cfg.linear_calibration = args.linear

    try:
        ctrl.apply_to_device(cfg)
        ctrl.save_profile("Default", cfg)
    except HidError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    finally:
        ctrl.close()
    start_daemon(cfg.scroll_multiplier, 0)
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

    p = sub.add_parser("set", help="change DPI, report rate, LOD, debounce or sleep timers")
    p.add_argument("--dpi", type=int, help="DPI of the active stage (50..26000)")
    p.add_argument("--stage", type=int, choices=range(1, 6), help="active DPI stage (1..5)")
    p.add_argument("--rate", type=int, choices=[125, 250, 500, 1000], help="report rate in Hz")
    p.add_argument("--lod", type=int, choices=[1, 2], help="lift-off distance in mm")
    p.add_argument("--debounce", type=int, choices=[6, 8, 12], help="button debounce in ms")
    p.add_argument("--sleep-24g", type=int, help="2.4 GHz deep-sleep timer (minutes)")
    p.add_argument("--sleep-ble", type=int, help="Bluetooth deep-sleep timer (minutes)")
    p.add_argument("--ripple", action=argparse.BooleanOptionalAction, help="ripple control")
    p.add_argument("--linear", action=argparse.BooleanOptionalAction, help="linear calibration")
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
    p.add_argument("device", help="e.g. /dev/hidraw6")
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
