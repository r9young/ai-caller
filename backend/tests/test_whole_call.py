"""Runs a whole call with stand-ins for audio devices and OpenAI (no hardware, no network).

Catches mistakes the unit tests miss, e.g. a crash while the call is being set up.
"""

import asyncio
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace as NS

from app.agent import conversation
from app.agent.call_audio import CallAudio
from app.agent.questions import Property
from app.audio.devices import AudioDevice
from app.config import Settings


class FakeLive:
    def __init__(self, config) -> None:
        self.session_id, self.said = "fake", []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc) -> None:
        pass

    async def send_audio(self, pcm: bytes) -> None:
        pass

    async def say(self, text: str) -> None:
        self.said.append(text)

    async def add_instructions(self, text: str) -> None:
        pass

    async def events(self):
        await asyncio.Event().wait()
        yield


def test_a_call_starts_runs_and_saves(tmp_path: Path, monkeypatch) -> None:
    dev = AudioDevice(0, "Fake", 1, 1, 24000.0)
    speaker = NS(write=lambda pcm: None, clear=lambda: None)

    @contextmanager
    def fake_audio(*args, **kwargs):
        yield CallAudio(speaker=speaker, gate=None, operator=None)

    monkeypatch.setattr(conversation, "select_devices", lambda s: (dev, dev))
    monkeypatch.setattr(conversation, "call_audio", fake_audio)
    monkeypatch.setattr(conversation, "LiveVoiceSession", FakeLive)
    settings = Settings(
        _env_file=None,
        openai_api_key="k",
        sessions_dir=tmp_path,
        booklet_path=tmp_path / "none.yaml",
    )
    messages: list[dict] = []

    async def emit(m: dict) -> None:
        messages.append(m)

    async def run() -> None:
        task = asyncio.create_task(
            conversation.VoiceConversation(settings, emit, Property("ハイツ", "305")).run()
        )
        await asyncio.sleep(0.5)
        assert not task.done(), task.exception() if task.done() else ""  # still running, no crash
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    asyncio.run(run())
    assert any(m.get("state") == "running" for m in messages if m["type"] == "state")
    assert not [m for m in messages if m["type"] == "error"]
    assert (next(tmp_path.iterdir()) / "meta.json").exists()  # the call was saved
