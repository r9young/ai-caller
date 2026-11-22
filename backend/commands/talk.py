"""`cli.py talk`: the full call about one property, in the terminal (you play the agent)."""

import argparse
import asyncio
import contextlib

from app.agent.conversation import VoiceConversation
from app.agent.questions import Property
from app.config import get_settings
from commands.common import api_key, fail
from commands.transcript_printer import TranscriptPrinter


def run(args: argparse.Namespace) -> int:
    settings = get_settings()
    if not api_key(settings):
        return fail("OPENAI_API_KEY is not set. Add it to backend/.env and try again.")
    prop = Property(name=args.property, room=args.room)
    print(f"Calling about {prop.spoken()}. Answer as the agent. Ctrl+C to stop.")
    conversation = VoiceConversation(settings, TranscriptPrinter(), prop)
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(conversation.run())
    print("\nStopped.")
    return 0


def register(sub: argparse._SubParsersAction) -> None:
    talk = sub.add_parser("talk", help="full three-question call; you play the agent")
    talk.add_argument("--property", default="シティハウス東京新橋", help="property name")
    talk.add_argument("--room", default="712", help="room number")
    talk.set_defaults(func=run)
