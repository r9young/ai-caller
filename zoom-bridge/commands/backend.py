"""`cli.py backend`: start the AI backend wired to the cables (no .env edits)."""

import argparse
import os
from pathlib import Path

from bridge.cables import AGENT_CABLE, AI_CABLE

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent / "backend"
BACKEND_ENV = {
    "AUDIO_INPUT_DEVICE": AGENT_CABLE,  # backend hears the call
    "AUDIO_OUTPUT_DEVICE": AI_CABLE,  # backend speaks into the call
    "AUDIO_ECHO_MODE": "full_duplex",  # no room microphone, so no echo to guard against
}


def run(_: argparse.Namespace) -> int:
    print("Starting backend wired to the cables:", flush=True)
    for key, value in BACKEND_ENV.items():
        print(f"  {key}={value}", flush=True)
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"} | BACKEND_ENV
    os.chdir(BACKEND_DIR)
    os.execvpe("uv", ["uv", "run", "python", "-m", "app.main"], env)


def register(sub: argparse._SubParsersAction) -> None:
    sub.add_parser("backend", help="start the AI backend wired to the cables").set_defaults(
        func=run
    )
