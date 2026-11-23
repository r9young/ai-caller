"""Step 7: operator controls (jump in / ask AI). No audio hardware, no network."""

import asyncio
import struct

import pytest
from fastapi.testclient import TestClient

from app.agent.call_router import CallRouter
from app.api.console_state import console
from app.audio.devices import AudioDevice
from app.audio.mixed_output import MixedOutput
from app.audio.pcm import mix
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
    r.clear_call_output = lambda: cleared.append(True)

    async def emit(m: dict) -> None:
        notes.append(m)

    r.emit = emit
    return r, live, [*notes, cleared]


def test_modes_route_audio_correctly() -> None:
    r, _live, _ = ready_router()
    assert (r.ai_to_call, r.operator_to_call, r.operator_to_ai) == (True, False, False)
    asyncio.run(r.set_takeover(True))
    assert (r.ai_to_call, r.operator_to_call, r.operator_to_ai) == (False, True, True)
    asyncio.run(r.set_asking(True))
    assert (r.ai_to_call, r.operator_to_call, r.operator_to_ai) == (False, False, True)
    assert r.input_speaker() == "operator"
    asyncio.run(r.set_asking(False))
    asyncio.run(r.set_takeover(False))
    assert (r.ai_to_call, r.takeover, r.asking) == (True, False, False)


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


@pytest.fixture
def client():
    with TestClient(create_app(Settings(_env_file=None))) as c:
        yield c
    console.router, console.task = None, None


def test_controls_api(client: TestClient) -> None:
    assert client.post("/test/takeover", json={"on": True}).status_code == 409  # no call

    async def never_ends() -> None:
        await asyncio.Event().wait()

    r, _live, _ = ready_router()
    console.router = r
    console.task = asyncio.new_event_loop().create_task(never_ends())  # "running"
    try:
        assert client.post("/test/ask", json={"on": True}).status_code == 409  # jump in first
        assert client.post("/test/takeover", json={"on": True}).json()["takeover"] is True
        assert client.post("/test/ask", json={"on": True}).json()["asking"] is True
    finally:
        console.task.cancel()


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
