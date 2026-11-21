"""Test console routes, with a fake conversation (no audio, no network)."""

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.agent.conversation import is_silent
from app.api.test_console import console
from app.config import Settings
from app.main import create_app


async def fake_run(settings: Settings, emit: Any) -> None:
    await emit({"type": "state", "state": "running"})
    await emit({"type": "transcript", "speaker": "ai", "text": "お忙しいところ"})
    await asyncio.Event().wait()  # run until stopped


@pytest.fixture
def client():
    console.run_factory = fake_run
    with TestClient(create_app(Settings(_env_file=None))) as c:
        yield c
    console.task = None
    console.state = {"type": "state", "state": "idle"}


def test_page_is_served(client: TestClient) -> None:
    response = client.get("/test")
    assert response.status_code == 200
    assert "Test Console" in response.text


def test_start_streams_events_and_stop_returns_to_idle(client: TestClient) -> None:
    with client.websocket_connect("/test/ws") as ws:
        assert ws.receive_json() == {"type": "state", "state": "idle"}
        assert client.post("/test/start").status_code == 200
        assert ws.receive_json() == {"type": "state", "state": "running"}
        assert ws.receive_json() == {
            "type": "transcript",
            "speaker": "ai",
            "text": "お忙しいところ",
        }

        assert client.post("/test/start").status_code == 409  # already running

        assert client.post("/test/stop").status_code == 200
        assert ws.receive_json() == {"type": "state", "state": "idle"}


def test_errors_are_reported_then_idle(client: TestClient) -> None:
    async def failing_run(settings: Settings, emit: Any) -> None:
        raise ValueError("OPENAI_API_KEY is not set")

    console.run_factory = failing_run
    with client.websocket_connect("/test/ws") as ws:
        ws.receive_json()
        client.post("/test/start")
        assert ws.receive_json() == {
            "type": "error",
            "message": "ValueError: OPENAI_API_KEY is not set",
        }
        assert ws.receive_json() == {"type": "state", "state": "idle"}


def test_is_silent() -> None:
    assert is_silent(bytes(4800))
    assert not is_silent(b"\x00\x00\x01\x00")
