"""Terminal test harness for the backend (no frontend needed).

Usage:
    uv run python cli.py devices    # list audio devices and show which ones .env selects
"""

import argparse
import sys

from app.audio.devices import DeviceSelectionError, format_device_table, list_devices
from app.audio.devices import select_devices as select_audio_devices
from app.config import get_settings


def cmd_devices(_: argparse.Namespace) -> int:
    print("Audio devices (I = system default input, O = system default output):")
    print(format_device_table(list_devices()))
    print()
    try:
        mic, out = select_audio_devices(get_settings())
    except DeviceSelectionError as e:
        print(f"Selection error: {e}", file=sys.stderr)
        return 1
    print(f"Selected input:  [{mic.index}] {mic.name}")
    print(f"Selected output: [{out.index}] {out.name}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AI Caller backend test harness")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("devices", help="list and select audio devices").set_defaults(func=cmd_devices)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
