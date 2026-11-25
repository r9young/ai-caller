"""Phone bridge: connect iPhone calls (via FaceTime on the Mac) to the AI backend.

uv run python cli.py check [--fix]     check the BlackHole cables (and fix volume/mute)
uv run python cli.py backend           start the backend wired to the cables
uv run python cli.py call <number>
                                       only numbers in allowed_numbers.txt; asks you to
                                       confirm, then routes audio, dials via iPhone, listens in;
                                       Enter or Ctrl+C ends and restores audio
uv run python cli.py monitor           only listen in (both sides) on your headset
uv run python cli.py restore           put the Mac's sound devices back
"""

import argparse
import contextlib
import os
import sys
from pathlib import Path

from bridge import allowlist, dialer, system_audio
from bridge import coreaudio as ca
from bridge.cables import AGENT_CABLE, AI_CABLE, CABLES, check_cable, fix_cable, loopback_ratio
from bridge.monitor import Monitor

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
BACKEND_ENV = {
    "AUDIO_INPUT_DEVICE": AGENT_CABLE,  # backend hears the call
    "AUDIO_OUTPUT_DEVICE": AI_CABLE,  # backend speaks into the call
    "AUDIO_ECHO_MODE": "full_duplex",  # no room microphone, so no echo to guard against
}
NOT_FOR_MONITOR = ("BlackHole", "Multi-Output", "Aggregate")


def pick_monitor_device(preferred: str | None) -> str:
    """A real output (headset/speakers) for listening in; never a cable or combined device."""
    outputs = [d.name for d in ca.list_devices() if d.has_output]
    if preferred:
        if any(bad in preferred for bad in NOT_FOR_MONITOR):
            raise SystemExit(f"Refusing to monitor on {preferred!r}: the AI could hear itself.")
        if preferred not in outputs:
            raise SystemExit(f"No output device named {preferred!r}. Outputs: {', '.join(outputs)}")
        return preferred
    real = [n for n in outputs if not any(bad in n for bad in NOT_FOR_MONITOR)]
    if not real:
        raise SystemExit("No headset or speakers found for listening in.")
    # Prefer anything external (headset) over the built-in speakers.
    return next((n for n in real if "MacBook" not in n), real[0])


def cmd_check(args: argparse.Namespace) -> int:
    ok = True
    for name in CABLES:
        status = check_cable(name)
        if status.problems() and args.fix and status.present:
            fix_cable(name)
            print(f"Fixed: {', '.join(status.problems())}")
            status = check_cable(name)
        problems = status.problems()
        if problems:
            ok = False
            print(f"✗ {name}: {'; '.join(problems)}")
            continue
        ratio = loopback_ratio(name)
        healthy = ratio >= 0.5
        ok &= healthy
        print(f"{'✓' if healthy else '✗'} {name}: passes {ratio:.0%} of test audio")
    print()
    print(f"Default sound devices now: {system_audio.current_defaults()}")
    print(f"Listen-in device would be: {pick_monitor_device(None)}")
    if not ok:
        print("\nProblems found." + ("" if args.fix else " Try: uv run python cli.py check --fix"))
    return 0 if ok else 1


def cmd_backend(_: argparse.Namespace) -> int:
    env = {**os.environ, **BACKEND_ENV}
    print("Starting backend wired to the cables:")
    for k, v in BACKEND_ENV.items():
        print(f"  {k}={v}")
    os.chdir(BACKEND_DIR)
    os.execvpe("uv", ["uv", "run", "python", "-m", "app.main"], env)
    return 0  # not reached


def cmd_call(args: argparse.Namespace) -> int:
    for name in CABLES:
        problems = check_cable(name).problems()
        if problems:
            print(
                f"✗ {'; '.join(problems)}\nRun: uv run python cli.py check --fix", file=sys.stderr
            )
            return 1
    try:
        number = dialer.normalize(args.number)
        reason = allowlist.blocked_reason(number, allowlist.load(), force=args.force)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    if reason:
        print(f"✗ {reason}", file=sys.stderr)
        return 1
    try:
        typed = input(f"About to call {number}. Type its last 4 digits to dial: ")
    except (KeyboardInterrupt, EOFError):
        typed = ""
    if not allowlist.confirmed(number, typed):
        print("Not confirmed. Nothing was dialed.", file=sys.stderr)
        return 1
    monitor_device = None if args.no_monitor else pick_monitor_device(args.monitor)

    saved = system_audio.route_for_call()
    print(f"Routed Mac audio to the cables (saved previous: {saved}).")
    try:
        monitor = Monitor(monitor_device) if monitor_device else None
        if monitor:
            monitor.start()
            print(f"Listening in on: {monitor_device}")
        dialer.dial(number)
        print(f"Dialing {number} via your iPhone. Confirm the call in the macOS popup.")
        print("When the agent answers, press Start on http://127.0.0.1:8000/test")
        print("Press Enter (or Ctrl+C) when the call is over.")
        with contextlib.suppress(KeyboardInterrupt, EOFError):
            input()
        if monitor:
            monitor.stop()
    finally:
        restored = system_audio.restore()
        print(f"Restored Mac audio: {restored}")
    print("Hang up in FaceTime if the call is still open.")
    return 0


def cmd_monitor(args: argparse.Namespace) -> int:
    device = pick_monitor_device(args.device)
    print(f"Listening in on {device} (both sides). Press Enter or Ctrl+C to stop.")
    with Monitor(device), contextlib.suppress(KeyboardInterrupt, EOFError):
        input()
    return 0


def cmd_restore(_: argparse.Namespace) -> int:
    restored = system_audio.restore()
    print(f"Restored: {restored}" if restored else "Nothing to restore.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Connect iPhone calls to the AI backend")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="check the BlackHole cables")
    check.add_argument("--fix", action="store_true", help="set cable volume to 100%%, unmute")
    check.set_defaults(func=cmd_check)

    sub.add_parser("backend", help="start the backend wired to the cables").set_defaults(
        func=cmd_backend
    )

    call = sub.add_parser("call", help="route audio, dial via iPhone, listen in")
    call.add_argument("number", help="phone number listed in allowed_numbers.txt")
    call.add_argument(
        "--force", action="store_true", help="allow a number not in allowed_numbers.txt"
    )
    call.add_argument("--monitor", help="device to listen in on (default: your headset)")
    call.add_argument("--no-monitor", action="store_true", help="don't listen in")
    call.set_defaults(func=cmd_call)

    monitor = sub.add_parser("monitor", help="only listen in on both sides")
    monitor.add_argument("--device", help="device to listen in on")
    monitor.set_defaults(func=cmd_monitor)

    sub.add_parser("restore", help="put the Mac's sound devices back").set_defaults(
        func=cmd_restore
    )

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
