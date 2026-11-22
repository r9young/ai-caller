"""Helpers for `cli.py say`: keep Live's input open, and listen until the AI goes quiet."""

import asyncio
import time

from app.agent.live_events import AiAudio, AiTranscriptDelta, SessionClosed, SessionError
from app.agent.live_session import LiveVoiceSession
from app.audio.pcm import level
from app.audio.speaker_output import SpeakerOutput
from commands.common import fail

VOICE_LEVEL = 0.005  # AI output above this counts as speech (Live streams silence too)


async def feed_silence(live: LiveVoiceSession) -> None:
    """Live needs a continuous input stream (like an open phone line)."""
    chunk = bytes(960)  # 20 ms of silence
    while True:
        await live.send_audio(chunk)
        await asyncio.sleep(0.02)


async def listen_until_quiet(
    live: LiveVoiceSession, speaker: SpeakerOutput, transcript: list[str], quiet_after: float
) -> float:
    """Play the AI's speech; return seconds of audible speech (0 = failure)."""
    speech_bytes = 0
    last_voice: float | None = None
    async for event in live.events():
        if isinstance(event, AiAudio):
            speaker.write(event.pcm)
            if level(event.pcm) > VOICE_LEVEL:
                last_voice = time.monotonic()
                speech_bytes += len(event.pcm)
            elif last_voice and time.monotonic() - last_voice > quiet_after:
                break
        elif isinstance(event, AiTranscriptDelta):
            transcript.append(event.text)
        elif isinstance(event, SessionError):
            fail(f"Live error: {event.message}")
            break
        elif isinstance(event, SessionClosed):
            break
    return speech_bytes / 2 / 24000
