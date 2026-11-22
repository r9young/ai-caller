"""`cli.py say`: connect to OpenAI Live and have the AI speak one sentence."""

import argparse
import asyncio

from app.agent.live_config import live_config_from
from app.agent.live_session import LiveSessionError, LiveVoiceSession
from app.audio.speaker_output import SpeakerOutput
from app.config import get_settings
from commands.common import api_key, fail, pick_devices
from commands.say_listen import feed_silence, listen_until_quiet

OPENING_LINE = (
    "お忙しいところ失礼いたします。AIアシスタントです。"
    "物件の空室状況についてお伺いしてもよろしいでしょうか。"
)
INSTRUCTIONS = (
    "You are a polite Japanese-speaking AI assistant calling a real estate agent. "
    "Always speak natural, polite business Japanese (敬語)."
)


async def _say(text: str, timeout: float) -> int:
    settings = get_settings()
    if not api_key(settings):
        return fail("OPENAI_API_KEY is not set. Add it to backend/.env and try again.")
    devices = pick_devices(settings)
    if devices is None:
        return 1
    config = live_config_from(settings, INSTRUCTIONS)
    transcript: list[str] = []
    print(f"Connecting to OpenAI Live ({config.model}, voice {config.voice})...")
    with SpeakerOutput(devices[1]) as speaker:
        try:
            async with LiveVoiceSession(config) as live:
                print(f"Connected. AI speaking on '{devices[1].name}'...")
                await live.say(f"Say exactly this sentence, in Japanese, and nothing else: {text}")
                feeder = asyncio.create_task(feed_silence(live))
                try:
                    speech = await asyncio.wait_for(
                        listen_until_quiet(live, speaker, transcript, quiet_after=2.0), timeout
                    )
                except TimeoutError:
                    speech = 0.0
                    fail(f"Timed out after {timeout:.0f}s waiting for the AI.")
                finally:
                    feeder.cancel()
        except LiveSessionError as e:
            return fail(f"Could not start Live session: {e}")
        await asyncio.to_thread(speaker.wait_until_drained, 30)
    print(f"AI said:  {''.join(transcript) or '(no transcript)'}")
    print(f"Speech:   {speech:.1f}s of audible AI audio")
    return 0 if speech > 0 else fail("No audio was received from the AI.")


def run(args: argparse.Namespace) -> int:
    return asyncio.run(_say(args.text, args.timeout))


def register(sub: argparse._SubParsersAction) -> None:
    say = sub.add_parser("say", help="connect to OpenAI Live; AI speaks one sentence")
    say.add_argument("--text", default=OPENING_LINE, help="Japanese sentence for the AI to say")
    say.add_argument("--timeout", type=float, default=30, help="seconds to wait for the AI")
    say.set_defaults(func=run)
