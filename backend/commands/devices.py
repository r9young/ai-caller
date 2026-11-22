"""`cli.py devices`: list audio devices and show which ones .env selects."""

import argparse

from app.audio.devices import format_device_table, list_devices
from app.config import get_settings
from commands.common import pick_devices


def run(_: argparse.Namespace) -> int:
    print("Audio devices (I = system default input, O = system default output):")
    print(format_device_table(list_devices()))
    print()
    settings = get_settings()
    devices = pick_devices(settings)
    if devices is None:
        return 1
    mic, out = devices
    print(f"Selected input:  [{mic.index}] {mic.name}")
    print(f"Selected output: [{out.index}] {out.name}")
    print(f"Echo mode:       {settings.audio_echo_mode}")
    return 0


def register(sub: argparse._SubParsersAction) -> None:
    sub.add_parser("devices", help="list and select audio devices").set_defaults(func=run)
