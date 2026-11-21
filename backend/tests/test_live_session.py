"""Live wrapper logic, tested with stand-in SDK events (no network)."""

import base64
from types import SimpleNamespace as NS

import pytest
from openai.types.live import SessionConfig

from app.agent.live_session import (
    AgentTranscriptDelta,
    AiAudio,
    AiTranscriptDelta,
    LiveConfig,
    LiveVoiceSession,
    SessionClosed,
    SessionError,
    SessionInfo,
    build_session_config,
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


def test_session_config_is_valid_for_sdk() -> None:
    """The payload must parse as the SDK's SessionConfig (catches field/shape mistakes)."""
    payload = build_session_config(LiveConfig(api_key="k", instructions="x"))
    parsed = SessionConfig.model_validate(payload)
    assert parsed.model == "gpt-live-1.1"
    assert parsed.audio.format.rate == 24000
    assert parsed.audio.output.voice == "shida"
    assert parsed.delegation.responses.model == "gpt-6-luna"
    assert [t.type for t in parsed.delegation.responses.tools] == ["web_search"]


def test_delegation_options() -> None:
    no_search = build_session_config(
        LiveConfig(api_key="k", instructions="x", delegate_web_search=False)
    )
    assert no_search["delegation"]["responses"]["tools"] == []
    no_delegate = build_session_config(
        LiveConfig(api_key="k", instructions="x", delegate_model=None)
    )
    assert "delegation" not in no_delegate
    SessionConfig.model_validate(no_delegate)


def test_missing_api_key_is_rejected() -> None:
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        LiveVoiceSession(LiveConfig(api_key="", instructions="x"))
