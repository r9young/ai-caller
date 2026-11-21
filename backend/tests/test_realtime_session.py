"""Realtime wrapper logic, tested with stand-in SDK events (no network)."""

from types import SimpleNamespace as NS

import pytest

from app.agent.realtime_session import (
    AgentTranscript,
    AiAudio,
    AiAudioDone,
    AiAudioInterrupted,
    AiTranscriptDelta,
    AiTurnDone,
    RealtimeConfig,
    RealtimeVoiceSession,
    SessionError,
    build_model_settings,
    translate,
)


def raw(**data: object) -> NS:
    return NS(type="raw_model_event", data=NS(**data))


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        (NS(type="audio", audio=NS(data=b"\x01\x02")), AiAudio(b"\x01\x02")),
        (NS(type="audio_end"), AiAudioDone()),
        (NS(type="audio_interrupted"), AiAudioInterrupted()),
        (NS(type="error", error="bad key"), SessionError("bad key")),
        (
            raw(type="transcript_delta", item_id="i1", delta="お忙しい"),
            AiTranscriptDelta("i1", "お忙しい"),
        ),
        (
            raw(type="input_audio_transcription_completed", item_id="i2", transcript="はい"),
            AgentTranscript("i2", "はい"),
        ),
        (raw(type="turn_ended"), AiTurnDone()),
        (raw(type="usage"), None),
        (NS(type="history_updated"), None),
    ],
)
def test_translate(event: NS, expected: object) -> None:
    assert translate(event) == expected


def test_model_settings_use_app_audio_format_and_japanese() -> None:
    settings = build_model_settings(RealtimeConfig(api_key="k", instructions="x", voice="cedar"))
    assert settings["input_audio_format"] == "pcm16"
    assert settings["output_audio_format"] == "pcm16"
    assert settings["voice"] == "cedar"
    assert settings["input_audio_transcription"]["language"] == "ja"


def test_missing_api_key_is_rejected() -> None:
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        RealtimeVoiceSession(RealtimeConfig(api_key="", instructions="x"))


def test_response_create_message_is_accepted_by_sdk() -> None:
    """The SDK silently drops raw messages it can't validate, so check ours converts."""
    from agents.realtime.model_inputs import RealtimeModelSendRawMessage
    from agents.realtime.openai_realtime import _ConversionHelper

    message = {"type": "response.create", "other_data": {"response": {"instructions": "Say: はい"}}}
    event = _ConversionHelper.try_convert_raw_message(RealtimeModelSendRawMessage(message=message))
    assert event is not None
    assert event.type == "response.create"
