"""Our own small event types for what OpenAI Live sends, and the translation to them.

Keeping SDK event names in this one file means SDK changes stay here, and the rest of
the app (and the tests) work with plain dataclasses.
"""

import base64
from dataclasses import dataclass
from typing import Any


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
