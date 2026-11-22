"""Live session settings and the session.start payload (no network)."""

import pytest
from openai.types.live import SessionConfig

from app.agent.live_config import LiveConfig, build_session_config
from app.agent.live_session import LiveVoiceSession


def test_session_config_is_valid_for_sdk() -> None:
    """The payload must parse as the SDK's SessionConfig (catches field/shape mistakes)."""
    parsed = SessionConfig.model_validate(build_session_config(LiveConfig("k", "x")))
    assert parsed.model == "gpt-live-1.1"
    assert parsed.audio.format.rate == 24000
    assert parsed.audio.output.voice == "shida"
    assert parsed.delegation.responses.model == "gpt-6-luna"
    assert [t.type for t in parsed.delegation.responses.tools] == ["web_search"]


def test_delegation_options() -> None:
    no_search = build_session_config(LiveConfig("k", "x", delegate_web_search=False))
    assert no_search["delegation"]["responses"]["tools"] == []
    no_delegate = build_session_config(LiveConfig("k", "x", delegate_model=None))
    assert "delegation" not in no_delegate
    SessionConfig.model_validate(no_delegate)


def test_missing_api_key_is_rejected() -> None:
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        LiveVoiceSession(LiveConfig(api_key="", instructions="x"))
