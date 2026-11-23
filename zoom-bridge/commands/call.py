"""`cli.py call NUMBER`: fix cables, dial in Zoom, and listen in until Enter."""

import argparse

from bridge import dialer, zoom_app
from bridge.cables import ensure_cables
from bridge.monitor import Monitor
from bridge.monitor_device import pick_monitor_device
from commands.common import fail, wait_for_enter


def run(args: argparse.Namespace) -> int:
    problems = ensure_cables()
    if problems:
        return fail("✗ " + "\n✗ ".join(problems))
    if not zoom_app.installed():
        return fail("Zoom app not found in /Applications.")
    try:
        link = dialer.zoom_link(args.number, args.country)
        monitor_device = None if args.no_monitor else pick_monitor_device(args.monitor)
    except ValueError as e:
        return fail(str(e))
    if not zoom_app.running():
        zoom_app.launch()
    print(f"Dialing {link.removeprefix('zoomphonecall://')} in Zoom...")
    dialer.dial(args.number, args.country)
    print("When the agent answers, press Start on http://127.0.0.1:8000/test")
    print("Hang up in Zoom when done, then press Enter here.")
    if monitor_device:
        print(f"Listening in on: {monitor_device}")
        with Monitor(monitor_device):
            wait_for_enter()
    else:
        wait_for_enter()
    return 0


def register(sub: argparse._SubParsersAction) -> None:
    call = sub.add_parser("call", help="dial in Zoom and listen in")
    call.add_argument("number", help="phone number, e.g. 03-1234-5678 or +81312345678")
    call.add_argument("--country", default="81", help="country code for local numbers (81)")
    call.add_argument("--monitor", help="device to listen in on (default: your headset)")
    call.add_argument("--no-monitor", action="store_true", help="don't listen in")
    call.set_defaults(func=run)
