"""`cli.py echo`: audio round-trip test (record+playback, or live with headphones)."""

import argparse

from app.config import get_settings
from commands.common import pick_devices
from commands.echo_live import echo_live
from commands.echo_record import echo_record


def run(args: argparse.Namespace) -> int:
    settings = get_settings()
    devices = pick_devices(settings)
    if devices is None:
        return 1
    mic_dev, out_dev = devices
    mode = args.mode or ("live" if settings.audio_echo_mode == "full_duplex" else "record")
    if mode == "live":
        return echo_live(mic_dev, out_dev, args.seconds or 10, args.force)
    return echo_record(
        mic_dev, out_dev, args.seconds or 5, settings.audio_echo_mode, settings.audio_echo_tail_ms
    )


def register(sub: argparse._SubParsersAction) -> None:
    echo = sub.add_parser("echo", help="audio round-trip test (mic -> output)")
    echo.add_argument("--mode", choices=["live", "record"], help="default: from AUDIO_ECHO_MODE")
    echo.add_argument("--seconds", type=float, help="duration (live: 10, record: 5)")
    echo.add_argument("--force", action="store_true", help="allow live mode on speakers")
    echo.set_defaults(func=run)
