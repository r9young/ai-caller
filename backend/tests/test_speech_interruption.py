"""An interruption cuts the current public turn and leaves later replies playable."""

import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import numpy as np
import pytest

from app.agent import call_end, call_router
from app.agent.answer_wait import CallSignals
from app.agent.call_audio import CallAudio
from app.agent.call_router import CallRouter
from app.agent.conversation_loops import handle_live
from app.agent.instructions import CLOSING
from app.agent.live_events import AgentTranscriptDelta, AiAudio, AiTranscriptDelta
from app.audio import speech_interruption
from app.audio.speech_interruption import (
    MAX_YIELD_S,
    ONSET_FRAMES,
    OUTPUT_PAUSE_BYTES,
    RELEASE_FRAMES,
    SpeechInterruption,
)

FRAME = np.full(480, 80, dtype=np.int16).tobytes()


def test_a_sustained_input_before_the_opening_cannot_cut_its_reply(monkeypatch):
    vad = Mock()
    vad.is_speech.return_value = True
    monkeypatch.setattr(speech_interruption.webrtcvad, "Vad", lambda mode: vad)
    detector = SpeechInterruption()
    assert not detector.hear(FRAME, playing=False)
    for _ in range(20):
        assert not detector.hear(FRAME, playing=True)
    assert not detector.yielding
    vad.is_speech.assert_called_with(FRAME[:320], 8000)


def test_quiet_broadband_line_noise_during_the_opener_is_ignored():
    detector = SpeechInterruption()
    rng = np.random.default_rng(1907)
    for _ in range(18):
        line_noise = rng.normal(0, 170, 480).astype(np.int16).tobytes()
        assert not detector.hear(line_noise, playing=False)
    for _ in range(100):
        detector.hear(bytes(960), playing=False)
    for _ in range(6):
        line_noise = rng.normal(0, 170, 480).astype(np.int16).tobytes()
        assert not detector.hear(line_noise, playing=True)
    assert not detector.yielding
    assert detector.last_speech == 0


def test_new_speech_cuts_once_releases_and_cannot_hold_a_call_indefinitely(monkeypatch):
    vad = Mock()
    clock = Mock(return_value=100)
    monkeypatch.setattr(speech_interruption.webrtcvad, "Vad", lambda mode: vad)
    monkeypatch.setattr(speech_interruption.time, "monotonic", clock)
    detector = SpeechInterruption()
    for end_of_speech in (True, False):
        vad.is_speech.return_value = True
        for _ in range(ONSET_FRAMES - 1):
            assert not detector.hear(FRAME, playing=True)
        assert detector.hear(FRAME, playing=True)
        assert detector.yielding
        if end_of_speech:
            vad.is_speech.return_value = False
            for _ in range(RELEASE_FRAMES):
                assert not detector.hear(FRAME, playing=False)
        else:
            clock.return_value += MAX_YIELD_S + 1
            for _ in range(10):
                assert not detector.hear(FRAME, playing=True)
        assert not detector.yielding


def test_interruption_and_takeover_mute_audio_except_for_a_requested_private_reply(monkeypatch):
    router, detector = CallRouter(), Mock()
    router.live = AsyncMock()
    monkeypatch.setattr(call_router, "PRIVATE_REPLY_QUIET_S", 0.01)
    detector.suppress_output.return_value = False
    speaker, operator = Mock(), Mock()
    audio = CallAudio(speaker, None, operator, detector)
    pcm, private, reply = b"\x01\x00", b"\x02\x00", b"\x03\x00"

    async def events():
        yield AiAudio(pcm)
        detector.suppress_output.return_value = True
        yield AiAudio(pcm)
        yield AgentTranscriptDelta("お名前は？")
        router.enabled = True
        await router.set_takeover(True)
        yield AgentTranscriptDelta("聞こえますか？")
        yield AiAudio(private)
        yield AiTranscriptDelta("Unheard fragment")
        await router.set_asking(True)
        await router.set_asking(False)
        yield AiAudio(private)
        yield AiTranscriptDelta("Your private answer.")
        handback = asyncio.create_task(router.set_takeover(False))
        await asyncio.sleep(0)
        assert not handback.done() and not router.ai_to_call
        yield AiAudio(private)
        await asyncio.wait_for(handback, timeout=1)
        detector.suppress_output.return_value = False
        yield AiAudio(reply)

    recorded, emit = [], AsyncMock()
    asyncio.run(
        handle_live(
            SimpleNamespace(events=events), audio, emit, {"ai": 0}, recorded.append, router=router
        )
    )
    assert [c.args for c in speaker.write.call_args_list] == [(pcm,), (reply,)]
    monitored = [c.args[1] for c in operator.headset.write.call_args_list]
    assert monitored == [pcm, private, private, reply]
    assert recorded == [pcm] + [bytes(len(pcm))] * 4 + [reply]
    assert [c.args[0] for c in emit.await_args_list] == [
        {"type": "transcript", "speaker": "agent", "text": "お名前は？"},
        {"type": "transcript", "speaker": "agent", "text": "聞こえますか？"},
        {"type": "transcript", "speaker": "ai_private", "text": "Your private answer."},
    ]


def test_a_distinct_ai_reply_gets_through_even_when_input_stays_voiced(monkeypatch):
    monkeypatch.setattr(speech_interruption.webrtcvad.Vad, "is_speech", lambda *args: True)
    detector = SpeechInterruption()
    for _ in range(ONSET_FRAMES):
        detector.hear(FRAME, playing=True)
    assert detector.suppress_output(FRAME)
    assert detector.suppress_output(bytes(OUTPUT_PAUSE_BYTES))
    assert not detector.hear(FRAME, playing=True)
    assert not detector.suppress_output(FRAME)


@pytest.mark.parametrize("reciprocal", [False, True])
def test_interrupted_goodbye_waits_for_the_question_or_a_mutual_farewell(monkeypatch, reciprocal):
    monkeypatch.setattr(call_end, "AFTER_CLOSING_QUIET_S", 0.02)

    async def run():
        signals = CallSignals()
        signals.ai_text(CLOSING)
        now = time.monotonic()
        cut = SimpleNamespace(last_cut=now, last_speech=now, yielding=True)
        task = asyncio.create_task(call_end.end_after_closing(signals, cut))
        await asyncio.sleep(0.22)
        assert not task.done()
        signals.ai_text(CLOSING)  # Live finishes generating the farewell while playback is muted
        signals.agent_text("はい、失礼いたします。" if reciprocal else "あの、お名前は？")
        await asyncio.sleep(0.22)
        cut.yielding = False
        if not reciprocal:
            await asyncio.sleep(0.22)
            assert not task.done()
            signals.ai_text("橋本です。")
            signals.ai_voice()
            await asyncio.sleep(0.22)
            assert not task.done()
            signals.ai_text(CLOSING)
            signals.ai_voice()
        await asyncio.wait_for(task, 0.6)

    asyncio.run(run())
