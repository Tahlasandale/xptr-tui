"""Command-line entrypoint for xptr-tui."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from xptr_tui import __version__
from xptr_tui.service import PointerService
from xptr_tui.storage import ConfigStore
from xptr_tui.ui import run_tui
from xptr_tui.xinput_backend import BackendError, InputBackend, XinputBackend


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="xptr-tui",
        description="Lightweight TUI for independent X11/libinput pointer configuration.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply saved settings to connected devices and exit (for ~/.xinitrc).",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List detected configurable pointer devices and exit.",
    )
    parser.add_argument(
        "--export-xorg",
        action="store_true",
        help="Print /etc/X11/xorg.conf.d/ InputClass snippet from saved settings.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Include virtual pointer devices (XTEST, keyd).",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to JSON config file (default: ~/.config/xptr-tui/config.json).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def run_cli(
    argv: list[str] | None = None,
    backend: InputBackend | None = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    store = ConfigStore(args.config)
    effective_backend = backend or XinputBackend()
    service = PointerService(
        backend=effective_backend,
        store=store,
        include_virtual=args.all,
    )

    if args.export_xorg:
        print(service.export_xorg(), end="")
        return 0

    if args.list:
        try:
            devices = service.list_devices()
        except BackendError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if not devices:
            print("No configurable pointer devices detected.")
            return 0
        for dev in devices:
            kind = "touchpad" if dev.is_touchpad else "pointer"
            usb = dev.usb_id or "-"
            saved = service.saved_property_count(dev)
            print(
                f"[{dev.device_id:>2}] {dev.name} ({kind}, usb={usb}, props={len(dev.properties)}, saved={saved})"
            )
        return 0

    if args.apply:
        try:
            report = service.apply_saved_config()
        except BackendError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(
            f"Applied {report.applied_count} setting(s)"
            + (
                f", skipped {len(report.skipped_devices)} disconnected device(s)"
                if report.skipped_devices
                else ""
            )
            + "."
        )
        for err in report.errors:
            print(f"Warning: {err}", file=sys.stderr)
        return 0 if not report.errors else 1

    return run_tui(service)


def main() -> int:
    return run_cli()


if __name__ == "__main__":
    raise SystemExit(main())
