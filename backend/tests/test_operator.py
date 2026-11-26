"""Step 7: operator controls (jump in / ask AI). No audio hardware, no network."""

import asyncio
import struct
from contextlib import nullcontext
from unittest.mock import Mock

import numpy as np
import pytest
import sounddevice as sd
from fastapi.testclient import TestClient

from app.agent import call_audio, call_router, operator_audio
from app.agent.call_router import CallRouter
from app.api.console_state import console
from app.audio.devices import AudioDevice
from app.audio.mixed_output import MixedOutput
from app.audio.pcm import SAMPLE_RATE, level, mix
from app.config import Settings
from app.main import create_app


class FakeLive:
    def __init__(self) -> None:
        self.told: list[str] = []
        self.said: list[str] = []

    async def add_instructions(self, text: str) -> None:
        self.told.append(text)

    async def say(self, text: str) -> None:
        self.said.append(text)


def ready_router() -> tuple[CallRouter, FakeLive, list]:
    r, live, cleared, notes = CallRouter("橋本"), FakeLive(), [], []
    r.enabled, r.live = True, live
    r.clear_ai_playback = lambda: cleared.append(True)

    async def emit(m: dict) -> None:
        notes.append(m)

    r.emit = emit
    return r, live, [*notes, cleared]


def test_modes_route_audio_correctly(monkeypatch) -> None:
    r, _live, _ = ready_router()
    monkeypatch.setattr(call_router, "PRIVATE_REPLY_WAIT_S", 0.01)

    async def run():
        assert (r.ai_to_call, r.operator_to_call, r.operator_to_ai) == (True, False, False)
        await r.set_takeover(True)
        assert (r.ai_to_call, r.operator_to_call, r.operator_to_ai) == (False, True, True)
        await r.set_asking(True)
        assert (r.ai_to_call, r.operator_to_call, r.operator_to_ai) == (False, False, True)
        assert r.input_speaker() == "operator"
        await r.set_asking(False)
        await asyncio.wait_for(r.set_takeover(False), timeout=1)  # no private answer arrived
        assert (r.ai_to_call, r.takeover, r.asking) == (True, False, False)

    asyncio.run(run())


def test_ai_is_told_about_each_mode_change() -> None:
    r, live, _ = ready_router()
    asyncio.run(r.set_takeover(True))
    asyncio.run(r.set_asking(True))
    assert "stay completely silent" in live.told[0]
    assert "PRIVATE QUESTION" in live.told[1] and "橋本様" in live.told[1]
    asyncio.run(r.set_takeover(False))
    assert "引き続きお伺いいたします" in live.said[0]


def test_asking_needs_takeover_and_controls_need_headphones() -> None:
    r, _live, _ = ready_router()
    asyncio.run(r.set_asking(True))
    assert r.asking is False  # not jumped in -> ignored
    off = CallRouter()
    asyncio.run(off.set_takeover(True))
    assert off.takeover is False  # not enabled (no headphones) -> ignored


def pcm(*samples: int) -> bytes:
    return struct.pack(f"<{len(samples)}h", *samples)


def test_mixing() -> None:
    assert mix(pcm(100, 200), pcm(1, 2, 3)) == pcm(101, 202, 3)
    assert mix(pcm(30000), pcm(30000)) == pcm(32767)  # clipped
    out = MixedOutput(AudioDevice(0, "Headphones", 0, 2, 48000.0), ("agent", "ai"))
    out.write("agent", pcm(10, 20))
    out.write("ai", pcm(1))
    assert out.pull(3) == pcm(11, 20, 0)


def test_call_matches_quiet_agent_to_aki_in_the_headset(monkeypatch) -> None:
    device = AudioDevice(0, "USB Headset", 1, 2, SAMPLE_RATE)
    inputs = Mock()
    monkeypatch.setattr(operator_audio, "resolve_device", lambda *_: device)
    monkeypatch.setattr(sd, "RawInputStream", inputs)
    monkeypatch.setattr(sd, "RawOutputStream", Mock())
    settings = Settings(_env_file=None, operator_input_device="mic", operator_output_device="usb")
    wave = np.sin(2 * np.pi * 250 * np.arange(480) / SAMPLE_RATE)
    aki = (6400 * wave).astype(np.int16).tobytes()
    quiet_agent = (45 * wave).astype(np.int16).tobytes()  # about 43 dB below Aki

    async def run():
        feed = Mock()
        with call_audio.call_audio(settings, device, device, feed, CallRouter()) as audio:
            capture = inputs.call_args.kwargs["callback"]  # agent's call input opens last
            headset = audio.operator.headset
            for _ in range(5):
                capture(quiet_agent, 480, None, None)
                monitored = headset.pull(480)
            assert level(monitored) == pytest.approx(level(aki), rel=0.1)
            feed.on_mic.assert_called_with(quiet_agent)
            assert audio.speaker.buffered_ms == 0
            headset.write("ai", aki)
            assert headset.pull(480) == aki

            # A jump in the caller's volume must still leave peak headroom.
            loud = (30000 * wave).astype(np.int16).tobytes()
            capture(loud, 480, None, None)
            played = np.frombuffer(headset.pull(480), np.int16).astype(float)
            assert 0 < np.max(np.abs(played)) < 0.9 * 32768
            assert np.all(played * wave >= 0)
            noise_floor = np.sign(wave).astype(np.int16).tobytes()
            for _ in range(2):
                capture(noise_floor, 480, None, None)
                monitored = headset.pull(480)
            assert monitored == noise_floor
            capture(bytes(960), 480, None, None)
            assert headset.pull(480) == bytes(960)

    asyncio.run(run())


def test_jump_in_clears_buffered_ai_but_keeps_agent_audio(monkeypatch) -> None:
    device = AudioDevice(0, "Headphones", 1, 2, 48000.0)
    headset = MixedOutput(device, ("agent", "ai"))
    speaker = Mock()
    operator = Mock(headset=headset, can_talk=True)
    monkeypatch.setattr(call_audio, "SpeakerOutput", lambda *_: nullcontext(speaker))
    monkeypatch.setattr(call_audio, "OperatorAudio", lambda *_: nullcontext(operator))
    monkeypatch.setattr(call_audio, "MicInput", lambda *args, **kwargs: nullcontext())
    settings = Settings(_env_file=None, operator_input_device="mic", operator_output_device="usb")

    async def run():
        router = CallRouter()
        with call_audio.call_audio(settings, device, device, Mock(), router):
            headset.write("ai", pcm(100, 100))
            headset.write("agent", pcm(10, 20))
            await router.set_takeover(True)
            speaker.clear.assert_called_once_with()
            assert headset.pull(2) == pcm(10, 20)

    asyncio.run(run())


@pytest.fixture
def client():
    with TestClient(create_app(Settings(_env_file=None))) as c:
        yield c
    console.router, console.task = None, None


def test_controls_api(client: TestClient, monkeypatch) -> None:
    assert client.post("/test/takeover", json={"on": True}).status_code == 409  # no call

    async def simulated_call(settings, emit, prop, wait_for_answer, router) -> None:
        router.enabled = True
        await asyncio.Event().wait()

    monkeypatch.setattr(console, "run_factory", simulated_call)
    assert client.post("/test/start", json={"property_name": "Test"}).status_code == 200
    try:
        assert client.post("/test/ask", json={"on": True}).status_code == 409  # jump in first
        assert client.post("/test/takeover", json={"on": True}).json()["takeover"] is True
        assert client.post("/test/ask", json={"on": True}).json()["asking"] is True
        assert client.post("/test/takeover", json={"on": False}).json()["takeover"] is False
    finally:
        client.post("/test/stop")


def test_pause_and_instructions() -> None:
    from app.agent.operator_actions import instruct, set_paused

    r, live, _ = ready_router()
    r.enabled = False  # pause + instructions work without headphones
    asyncio.run(set_paused(r, True))
    assert (r.paused, r.ai_to_call, r.ai_private) == (True, False, True)
    assert "PAUSE" in live.told[-1]
    asyncio.run(set_paused(r, False))
    assert r.ai_to_call and "Continue the call" in live.said[-1]
    asyncio.run(instruct(r, "ペット可か聞いて"))
    assert r.instructions == ["ペット可か聞いて"]
    assert "never read this out" in live.told[-1] and "ペット可か聞いて" in live.told[-1]
