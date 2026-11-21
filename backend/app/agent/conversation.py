"""A live voice conversation: Mac mic -> OpenAI Live -> speakers.

`VoiceConversation.run()` runs until cancelled (or the Live session closes) and reports
what happens through `emit(message)`, where each message is a JSON-ready dict:

    {"type": "state", "state": "connecting" | "running", ...details}
    {"type": "transcript", "speaker": "ai" | "agent", "text": "<delta>"}
    {"type": "level", "mic": 0.0-1.0, "ai": 0.0-1.0, "mic_muted": bool}
    {"type": "info" | "error", "message": "..."}

Used by the browser test console now; the step-5 conversation builds on it.
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from app.agent.live_session import (
    AgentTranscriptDelta,
    AiAudio,
    AiTranscriptDelta,
    LiveConfig,
    LiveVoiceSession,
    SessionClosed,
    SessionError,
    SessionInfo,
)
from app.audio.devices import select_devices
from app.audio.echo_mode import mic_gate
from app.audio.mic_input import MicInput
from app.audio.pcm import level
from app.audio.speaker_output import SpeakerOutput
from app.config import Settings

Emit = Callable[[dict[str, Any]], Awaitable[None]]

DEFAULT_INSTRUCTIONS = (
    "You are a polite AI assistant on a phone call, in Japanese, with a real estate agent. "
    "You are calling to ask about a rental property's availability. "
    "Speak natural, polite business Japanese (敬語). Keep each turn short: one or two "
    "sentences. After you ask a question, stop and wait for the agent to answer. Never "
    "answer for them, and do not keep talking while they are silent. If they stay silent "
    "for a long time, politely check whether they can hear you."
)
DEFAULT_OPENING = (
    "お忙しいところ失礼いたします。AIアシスタントです。"
    "物件の空室状況についてお伺いしてもよろしいでしょうか。"
)
LEVEL_INTERVAL = 0.1  # seconds between level updates
MIC_QUEUE_CHUNKS = 250  # ~5 s of 20 ms chunks; older audio is dropped if Live falls behind


def is_silent(pcm: bytes) -> bool:
    """True if the chunk is exact digital silence (what Live sends between turns)."""
    return not pcm.strip(b"\x00")


def live_config_from(settings: Settings, instructions: str) -> LiveConfig:
    key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else ""
    return LiveConfig(
        api_key=key,
        instructions=instructions,
        model=settings.openai_live_model,
        voice=settings.openai_live_voice,
        delegate_model=settings.openai_delegate_model or None,
        delegate_reasoning=settings.openai_delegate_reasoning,
        delegate_web_search=settings.openai_delegate_web_search,
    )


class VoiceConversation:
    def __init__(
        self,
        settings: Settings,
        emit: Emit,
        *,
        instructions: str = DEFAULT_INSTRUCTIONS,
        opening: str | None = DEFAULT_OPENING,
    ) -> None:
        self._settings = settings
        self._emit = emit
        self._instructions = instructions
        self._opening = opening

    async def run(self) -> None:
        settings = self._settings
        config = live_config_from(settings, self._instructions)
        mic_dev, out_dev = select_devices(settings)
        loop = asyncio.get_running_loop()
        mic_queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=MIC_QUEUE_CHUNKS)
        levels = {"mic": 0.0, "ai": 0.0}

        def enqueue(pcm: bytes) -> None:
            if mic_queue.full():
                mic_queue.get_nowait()
            mic_queue.put_nowait(pcm)

        def on_mic(pcm: bytes) -> None:  # audio thread
            levels["mic"] = level(pcm)
            loop.call_soon_threadsafe(enqueue, pcm)

        await self._emit({"type": "state", "state": "connecting"})
        with SpeakerOutput(out_dev) as speaker:
            gate = mic_gate(settings.audio_echo_mode, speaker, settings.audio_echo_tail_ms)
            with MicInput(mic_dev, on_mic, mute_when=gate):
                async with LiveVoiceSession(config) as live:
                    await self._emit(
                        {
                            "type": "state",
                            "state": "running",
                            "session_id": live.session_id,
                            "model": config.model,
                            "voice": config.voice,
                            "delegate_model": config.delegate_model,
                            "web_search": bool(
                                config.delegate_model and config.delegate_web_search
                            ),
                            "input_device": mic_dev.name,
                            "output_device": out_dev.name,
                            "echo_mode": settings.audio_echo_mode,
                        }
                    )
                    if self._opening:
                        await live.say(
                            f"Open the call by saying exactly this, then wait: {self._opening}"
                        )

                    async def pump_mic() -> None:
                        while True:
                            await live.send_audio(await mic_queue.get())

                    async def pump_levels() -> None:
                        while True:
                            await self._emit(
                                {
                                    "type": "level",
                                    "mic": round(levels["mic"], 4),
                                    "ai": round(levels["ai"], 4),
                                    "mic_muted": bool(gate and gate()),
                                }
                            )
                            levels["ai"] = 0.0
                            await asyncio.sleep(LEVEL_INTERVAL)

                    async def pump_events() -> None:
                        async for event in live.events():
                            if isinstance(event, AiAudio):
                                # Live streams silence between turns; only play real sound
                                # so the half-duplex mic gate sees when the AI really talks.
                                if not is_silent(event.pcm):
                                    speaker.write(event.pcm)
                                    levels["ai"] = max(levels["ai"], level(event.pcm))
                            elif isinstance(event, AiTranscriptDelta):
                                await self._emit(
                                    {"type": "transcript", "speaker": "ai", "text": event.text}
                                )
                            elif isinstance(event, AgentTranscriptDelta):
                                await self._emit(
                                    {"type": "transcript", "speaker": "agent", "text": event.text}
                                )
                            elif isinstance(event, SessionInfo):
                                await self._emit({"type": "info", "message": event.message})
                            elif isinstance(event, SessionError):
                                await self._emit({"type": "error", "message": event.message})
                            elif isinstance(event, SessionClosed):
                                await self._emit(
                                    {"type": "info", "message": f"Session closed: {event.reason}"}
                                )
                                return

                    tasks = [
                        asyncio.create_task(pump_mic()),
                        asyncio.create_task(pump_levels()),
                        asyncio.create_task(pump_events()),
                    ]
                    try:
                        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                        for task in done:
                            task.result()  # re-raise if a pump failed
                    finally:
                        for task in tasks:
                            task.cancel()
                        await asyncio.gather(*tasks, return_exceptions=True)
