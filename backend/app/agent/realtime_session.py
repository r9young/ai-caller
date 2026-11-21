"""Wraps an OpenAI Realtime session (via the OpenAI Agents SDK).

The rest of the app never touches the SDK directly. It talks to `RealtimeVoiceSession`:
- `send_audio(pcm)`        mic audio in (PCM16 / mono / 24 kHz)
- `request_response(...)`  ask the AI to speak now (e.g. its opening line)
- `events()`               simplified events out: AI audio, transcripts, turn end, errors

Translating SDK events into our own small event types (`translate`) keeps the SDK's
churn out of the rest of the code and makes the logic testable without a network.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from agents.realtime import RealtimeAgent, RealtimeRunner, RealtimeSession
from agents.realtime.model_inputs import RealtimeModelSendRawMessage


# --- Events delivered to the rest of the app --------------------------------------------
@dataclass(frozen=True)
class AiAudio:
    pcm: bytes


@dataclass(frozen=True)
class AiAudioDone:
    """The AI finished sending audio for the current response."""


@dataclass(frozen=True)
class AiAudioInterrupted:
    """The agent started talking; stop playing whatever AI audio is still queued."""


@dataclass(frozen=True)
class AiTranscriptDelta:
    item_id: str
    text: str


@dataclass(frozen=True)
class AgentTranscript:
    """What the human agent said (speech-to-text of the mic audio)."""

    item_id: str
    text: str


@dataclass(frozen=True)
class AiTurnDone:
    """The AI's response is complete (audio and transcript)."""


@dataclass(frozen=True)
class SessionError:
    message: str


VoiceEvent = (
    AiAudio
    | AiAudioDone
    | AiAudioInterrupted
    | AiTranscriptDelta
    | AgentTranscript
    | AiTurnDone
    | SessionError
)


def translate(event: Any) -> VoiceEvent | None:
    """Map one SDK session event to our event type (None = not interesting)."""
    kind = getattr(event, "type", None)
    if kind == "audio":
        return AiAudio(event.audio.data)
    if kind == "audio_end":
        return AiAudioDone()
    if kind == "audio_interrupted":
        return AiAudioInterrupted()
    if kind == "error":
        return SessionError(str(event.error))
    if kind == "raw_model_event":
        data = event.data
        if data.type == "transcript_delta":
            return AiTranscriptDelta(data.item_id, data.delta)
        if data.type == "input_audio_transcription_completed":
            return AgentTranscript(data.item_id, data.transcript)
        if data.type == "turn_ended":
            return AiTurnDone()
    return None


# --- Session ----------------------------------------------------------------------------
@dataclass(frozen=True)
class RealtimeConfig:
    api_key: str
    instructions: str
    model: str = "gpt-realtime-2.1"
    voice: str = "marin"
    transcription_model: str = "gpt-4o-mini-transcribe"
    language: str = "ja"


def build_model_settings(config: RealtimeConfig) -> dict[str, Any]:
    return {
        "model_name": config.model,
        "voice": config.voice,
        "modalities": ["audio"],
        "input_audio_format": "pcm16",  # 24 kHz mono, matches app.audio.pcm
        "output_audio_format": "pcm16",
        "input_audio_transcription": {
            "model": config.transcription_model,
            "language": config.language,
        },
        "turn_detection": {"type": "semantic_vad", "interrupt_response": True},
    }


class RealtimeVoiceSession:
    def __init__(self, config: RealtimeConfig) -> None:
        if not config.api_key:
            raise ValueError("OPENAI_API_KEY is not set (add it to backend/.env).")
        self._config = config
        self._session: RealtimeSession | None = None

    async def __aenter__(self) -> "RealtimeVoiceSession":
        agent = RealtimeAgent(name="real-estate-caller", instructions=self._config.instructions)
        runner = RealtimeRunner(
            agent,
            config={
                "model_settings": build_model_settings(self._config),  # type: ignore[typeddict-item]
                "tracing_disabled": True,
            },
        )
        session = await runner.run(model_config={"api_key": self._config.api_key})
        await session.__aenter__()
        self._session = session
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._session is not None:
            await self._session.__aexit__(*exc)
            self._session = None

    @property
    def _active(self) -> RealtimeSession:
        if self._session is None:
            raise RuntimeError("Realtime session is not connected (use `async with`).")
        return self._session

    async def send_audio(self, pcm: bytes) -> None:
        await self._active.send_audio(pcm)

    async def request_response(self, instructions: str | None = None) -> None:
        """Make the AI speak now, without waiting for the agent to say something."""
        message: dict[str, Any] = {"type": "response.create"}
        if instructions:
            message["other_data"] = {"response": {"instructions": instructions}}
        await self._active.model.send_event(RealtimeModelSendRawMessage(message=message))  # type: ignore[arg-type]

    async def events(self) -> AsyncIterator[VoiceEvent]:
        async for raw in self._active:
            event = translate(raw)
            if event is not None:
                yield event
