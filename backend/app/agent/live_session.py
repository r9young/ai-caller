"""Wraps an OpenAI Live session (`gpt-live-*`), optionally delegating to a Responses model.

The Live model is the voice: it listens, speaks, and handles turn-taking. When a task
needs more thought (or tools such as web search) it delegates to a Responses model
("delegated model") that the Live session manages on the server.

The rest of the app never touches the OpenAI SDK directly. It talks to `LiveVoiceSession`:
- `send_audio(pcm)`        mic audio in (PCM16 / mono / 24 kHz)
- `say(text)`              give the Live model something to tell the agent now
- `add_instructions(text)` private developer instructions during the call
- `events()`               simplified events out: AI audio, transcripts, errors, close

How Live behaves (learned from testing gpt-live-1.1):
- Input audio must stream continuously, like an open phone line; send silence when there
  is nothing to send. With no input the model never speaks.
- Output audio also streams continuously (100 ms chunks); silence when the AI is quiet.

`translate` maps SDK events to our own small event types, so SDK changes stay in this
file and the logic can be tested without a network.
"""

import base64
import contextlib
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from openai import AsyncOpenAI

from app.audio.pcm import SAMPLE_RATE


# --- Events delivered to the rest of the app --------------------------------------------
@dataclass(frozen=True)
class AiAudio:
    pcm: bytes


@dataclass(frozen=True)
class AiTranscriptDelta:
    """Part of what the AI is saying."""

    text: str


@dataclass(frozen=True)
class AgentTranscriptDelta:
    """Part of what the human agent said (speech-to-text of the mic audio)."""

    text: str


@dataclass(frozen=True)
class SessionInfo:
    message: str


@dataclass(frozen=True)
class SessionError:
    message: str


@dataclass(frozen=True)
class SessionClosed:
    reason: str


VoiceEvent = (
    AiAudio | AiTranscriptDelta | AgentTranscriptDelta | SessionInfo | SessionError | SessionClosed
)


def translate(event: Any) -> VoiceEvent | None:
    """Map one SDK server event to our event type (None = not interesting)."""
    kind = getattr(event, "type", None)
    if kind == "session.output_audio.delta":
        return AiAudio(base64.b64decode(event.delta))
    if kind == "session.output_transcript.delta":
        return AiTranscriptDelta(event.delta)
    if kind == "session.input_transcript.delta":
        return AgentTranscriptDelta(event.delta)
    if kind == "error":
        return SessionError(f"{event.error.code}: {event.error.message}")
    if kind == "info":
        return SessionInfo(f"{event.code}: {event.message}")
    if kind == "session.closed":
        return SessionClosed(event.reason)
    return None


# --- Session ----------------------------------------------------------------------------
@dataclass(frozen=True)
class LiveConfig:
    api_key: str
    instructions: str
    model: str = "gpt-live-1.1"
    voice: str = "shida"
    delegate_model: str | None = "gpt-6-luna"  # None = no delegated model
    delegate_reasoning: str = "medium"
    delegate_web_search: bool = True


def build_session_config(config: LiveConfig) -> dict[str, Any]:
    """The `session.start` payload."""
    session: dict[str, Any] = {
        "model": config.model,
        "instructions": config.instructions,
        "audio": {
            "format": {"type": "audio/pcm", "rate": SAMPLE_RATE},  # matches app.audio
            "output": {"voice": config.voice},
        },
    }
    if config.delegate_model:
        session["delegation"] = {
            "type": "responses",
            "responses": {
                "model": config.delegate_model,
                "reasoning": {"effort": config.delegate_reasoning},
                "tools": [{"type": "web_search"}] if config.delegate_web_search else [],
            },
        }
    return session


class LiveSessionError(RuntimeError):
    pass


class LiveVoiceSession:
    def __init__(self, config: LiveConfig) -> None:
        if not config.api_key:
            raise ValueError("OPENAI_API_KEY is not set (add it to backend/.env).")
        self._config = config
        self._manager: Any = None
        self._conn: Any = None
        self.session_id: str | None = None

    async def __aenter__(self) -> "LiveVoiceSession":
        client = AsyncOpenAI(api_key=self._config.api_key)
        self._manager = client.live.connect()
        self._conn = await self._manager.__aenter__()
        try:
            await self._conn.session.start(session=build_session_config(self._config))
            async for event in self._conn:
                if event.type == "session.started":
                    self.session_id = getattr(event.session, "id", None)
                    break
                if event.type == "error":
                    raise LiveSessionError(f"{event.error.code}: {event.error.message}")
        except BaseException:
            await self._manager.__aexit__(None, None, None)
            raise
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._manager is None:
            return
        with contextlib.suppress(Exception):  # connection may already be gone
            await self._conn.session.close()
        await self._manager.__aexit__(*exc)
        self._manager = self._conn = None

    @property
    def _active(self) -> Any:
        if self._conn is None:
            raise RuntimeError("Live session is not connected (use `async with`).")
        return self._conn

    async def send_audio(self, pcm: bytes) -> None:
        await self._active.session.input_audio.append(audio=base64.b64encode(pcm).decode())

    async def say(self, text: str) -> None:
        """Give the Live model something to communicate to the agent now."""
        await self._active.session.commentary.append(content=text, delegation_id=None)

    async def add_instructions(self, text: str) -> None:
        """Private developer instructions (not spoken, kept in the conversation)."""
        await self._active.session.instructions.append(content=text, delegation_id=None)

    async def events(self) -> AsyncIterator[VoiceEvent]:
        async for raw in self._active:
            event = translate(raw)
            if event is not None:
                yield event
