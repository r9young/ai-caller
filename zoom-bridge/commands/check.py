"""`cli.py check`: cables pass audio, Zoom is ready, and a listen-in device exists."""

import argparse

from bridge import zoom_app
from bridge.cables import CABLES, ensure_cables
from bridge.loopback import loopback_ratio
from bridge.monitor_device import pick_monitor_device


def run(_: argparse.Namespace) -> int:
    ok = True
    for problem in ensure_cables():  # fixes volume/mute; reports what it can't fix
        ok = False
        print(f"✗ {problem}")
    if ok:
        for name in CABLES:
            ratio = loopback_ratio(name)
            ok &= ratio >= 0.5
            print(f"{'✓' if ratio >= 0.5 else '✗'} {name}: passes {ratio:.0%} of test audio")
    print(f"{'✓' if zoom_app.installed() else '✗'} Zoom app installed")
    print(f"{'✓' if zoom_app.running() else '·'} Zoom app running")
    try:
        print(f"✓ Listen-in device: {pick_monitor_device()}")
    except ValueError as e:
        ok = False
        print(f"✗ {e}")
    print("\nZoom's own audio settings can't be checked from here: see `cli.py zoom-settings`.")
    return 0 if ok and zoom_app.installed() else 1


def register(sub: argparse._SubParsersAction) -> None:
    sub.add_parser("check", help="check cables, Zoom, listen-in device").set_defaults(func=run)
