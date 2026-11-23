"""`cli.py backend`: start the AI backend wired to the cables (no .env edits)."""

import argparse
import os
from pathlib import Path

from bridge.cables import AGENT_CABLE, AI_CABLE
from bridge.monitor_device import pick_monitor_device

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent / "backend"
BACKEND_ENV = {
    "AUDIO_INPUT_DEVICE": AGENT_CABLE,  # backend hears the call
    "AUDIO_OUTPUT_DEVICE": AI_CABLE,  # backend speaks into the call
    "AUDIO_ECHO_MODE": "full_duplex",  # no room microphone, so no echo to guard against
}
OPERATOR_MIC = "MacBook Pro Microphone"  # for "Jump in" / "Ask AI" (headset mics can starve)


def operator_env() -> dict[str, str]:
    """Operator controls: your mic, and your headset for listening in (never a cable)."""
    try:
        return {
            "OPERATOR_INPUT_DEVICE": OPERATOR_MIC,
            "OPERATOR_OUTPUT_DEVICE": pick_monitor_device(),
        }
    except ValueError:
        return {}


def run(_: argparse.Namespace) -> int:
    wiring = BACKEND_ENV | operator_env()
    print("Starting backend wired to the cables:", flush=True)
    for key, value in wiring.items():
        print(f"  {key}={value}", flush=True)
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"} | wiring
    os.chdir(BACKEND_DIR)
    os.execvpe("uv", ["uv", "run", "python", "-m", "app.main"], env)


def register(sub: argparse._SubParsersAction) -> None:
    sub.add_parser("backend", help="start the AI backend wired to the cables").set_defaults(
        func=run
    )
