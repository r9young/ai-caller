"""The three loops that run during a conversation.

- send_mic:    mic audio -> Live
- send_levels: mic/AI loudness -> UI, ten times a second
- handle_live: Live events -> speakers (audio) and UI (transcript, info, errors)
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from app.agent.answer_wait import CallSignals
from app.agent.call_audio import CallAudio
from app.agent.call_router import CallRouter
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
from app.audio.pcm import is_silent, level, mix

Emit = Callable[[dict[str, Any]], Awaitable[None]]
LEVEL_INTERVAL = 0.1  # seconds between level updates


async def send_mic(
    live: LiveVoiceSession,
    feed: MicFeed,
    record: Callable[[bytes], None] | None = None,
    audio: CallAudio | None = None,
    router: CallRouter | None = None,
) -> None:
    while True:
        pcm = await feed.queue.get()
        if audio and audio.operator and router and router.operator_to_ai:
            extra = audio.operator.pop()
            if extra:
                pcm = mix(pcm, extra)  # the AI hears the operator too (jumped in / asking)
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
    audio: CallAudio,
    emit: Emit,
    ai_level: dict[str, float],
    record: Callable[[bytes], None] | None = None,
    signals: CallSignals | None = None,
    router: CallRouter | None = None,
) -> None:
    async for event in live.events():
        if isinstance(event, AiAudio):
            muted = (router is not None and not router.allow_ai_playback(event.pcm)) or (
                audio.interruption
                and (router is None or router.ai_to_call)
                and audio.interruption.suppress_output(event.pcm)
            )
            if record:
                private_reply = router is not None and router.takeover
                record(bytes(len(event.pcm)) if muted or private_reply else event.pcm)
            if muted:
                continue  # the mic and Live's transcript stream keep running
            # Live streams silence between turns; only play real sound so the
            # half-duplex mic gate can see when the AI is really talking.
            if not is_silent(event.pcm):
                if signals:
                    signals.ai_voice()
                if router is None or router.ai_to_call:
                    audio.speaker.write(event.pcm)
                if audio.operator:
                    audio.operator.headset.write("ai", event.pcm)  # operator hears the AI
                ai_level["ai"] = max(ai_level["ai"], level(event.pcm))
        elif isinstance(event, AiTranscriptDelta):
            if router is not None and router.listen_only:
                continue  # stray generated speech was muted on both outputs
            private = router is not None and router.ai_private  # jumped in / paused
            if signals and not private:
                signals.ai_text(event.text)
            speaker = "ai_private" if private else "ai"
            await emit({"type": "transcript", "speaker": speaker, "text": event.text})
        elif isinstance(event, AgentTranscriptDelta):
            if signals:
                signals.agent_text(event.text)
            who = router.input_speaker() if router else "agent"
            await emit({"type": "transcript", "speaker": who, "text": event.text})
        elif isinstance(event, SessionInfo):
            await emit({"type": "info", "message": event.message})
        elif isinstance(event, SessionError):
            await emit({"type": "error", "message": event.message})
        elif isinstance(event, SessionClosed):
            await emit({"type": "info", "message": f"Session closed: {event.reason}"})
            return
