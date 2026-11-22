"""SDK events -> our events, with stand-in SDK objects (no network)."""

import base64
from types import SimpleNamespace as NS

import pytest

from app.agent.live_events import (
    AgentTranscriptDelta,
    AiAudio,
    AiTranscriptDelta,
    SessionClosed,
    SessionError,
    SessionInfo,
    translate,
)


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        (
            NS(type="session.output_audio.delta", delta=base64.b64encode(b"\x01\x02").decode()),
            AiAudio(b"\x01\x02"),
        ),
        (
            NS(type="session.output_transcript.delta", delta="お忙しい"),
            AiTranscriptDelta("お忙しい"),
        ),
        (NS(type="session.input_transcript.delta", delta="はい"), AgentTranscriptDelta("はい")),
        (
            NS(type="error", error=NS(code="invalid_api_key", message="bad key")),
            SessionError("invalid_api_key: bad key"),
        ),
        (NS(type="info", code="c", message="m"), SessionInfo("c: m")),
        (NS(type="session.closed", reason="expired"), SessionClosed("expired")),
        (NS(type="session.usage.updated"), None),
    ],
)
def test_translate(event: NS, expected: object) -> None:
    assert translate(event) == expected
