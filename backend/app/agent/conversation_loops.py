"""The three loops that run during a conversation.

- send_mic:    mic audio -> Live
- send_levels: mic/AI loudness -> UI, ten times a second
- handle_live: Live events -> speakers (audio) and UI (transcript, info, errors)
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from app.agent.answer_wait import CallSignals
from app.agent.live_events import (
    AgentTranscriptDelta,
    AiAudio,
    AiTranscriptDelta,
    SessionClosed,
    SessionError,
    SessionInfo,
)
from app.agent.live_session import LiveVoiceSession
from app.agent.mic_feed import MicFeed
from app.audio.pcm import is_silent, level
from app.audio.speaker_output import SpeakerOutput

Emit = Callable[[dict[str, Any]], Awaitable[None]]
LEVEL_INTERVAL = 0.1  # seconds between level updates


async def send_mic(
    live: LiveVoiceSession, feed: MicFeed, record: Callable[[bytes], None] | None = None
) -> None:
    while True:
        pcm = await feed.queue.get()
        if record:
            record(pcm)  # what the AI hears = the agent's side of the recording
        await live.send_audio(pcm)


async def send_levels(
    emit: Emit, feed: MicFeed, ai_level: dict[str, float], gate: Callable[[], bool] | None
) -> None:
    while True:
        await emit(
            {
                "type": "level",
                "mic": round(feed.level, 4),
                "ai": round(ai_level["ai"], 4),
                "mic_muted": bool(gate and gate()),
            }
        )
        ai_level["ai"] = 0.0
        await asyncio.sleep(LEVEL_INTERVAL)


async def handle_live(
    live: LiveVoiceSession,
    speaker: SpeakerOutput,
    emit: Emit,
    ai_level: dict[str, float],
    record: Callable[[bytes], None] | None = None,
    signals: CallSignals | None = None,
) -> None:
    async for event in live.events():
        if isinstance(event, AiAudio):
            if record:
                record(event.pcm)  # keep Live's silence too, so both sides stay in time
            # Live streams silence between turns; only play real sound so the
            # half-duplex mic gate can see when the AI is really talking.
            if not is_silent(event.pcm):
                if signals:
                    signals.ai_voice()
                speaker.write(event.pcm)
                ai_level["ai"] = max(ai_level["ai"], level(event.pcm))
        elif isinstance(event, AiTranscriptDelta):
            if signals:
                signals.ai_text(event.text)
            await emit({"type": "transcript", "speaker": "ai", "text": event.text})
        elif isinstance(event, AgentTranscriptDelta):
            if signals:
                signals.agent_text(event.text)
            await emit({"type": "transcript", "speaker": "agent", "text": event.text})
        elif isinstance(event, SessionInfo):
            await emit({"type": "info", "message": event.message})
        elif isinstance(event, SessionError):
            await emit({"type": "error", "message": event.message})
        elif isinstance(event, SessionClosed):
            await emit({"type": "info", "message": f"Session closed: {event.reason}"})
            return
