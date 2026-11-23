"""`cli.py monitor`: only listen in on both sides (agent + AI)."""

import argparse

from bridge.monitor import Monitor
from bridge.monitor_device import pick_monitor_device
from commands.common import fail, wait_for_enter


def run(args: argparse.Namespace) -> int:
    try:
        device = pick_monitor_device(args.device)
    except ValueError as e:
        return fail(str(e))
    print(f"Listening in on {device} (both sides). Press Enter to stop.")
    with Monitor(device):
        wait_for_enter()
    return 0


def register(sub: argparse._SubParsersAction) -> None:
    monitor = sub.add_parser("monitor", help="only listen in on both sides")
    monitor.add_argument("--device", help="device to listen in on")
    monitor.set_defaults(func=run)
