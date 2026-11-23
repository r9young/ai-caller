"""Test console routes, with a fake conversation (no audio, no network)."""

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.agent.questions import Property
from app.api.console_state import console
from app.audio.pcm import is_silent
from app.config import Settings
from app.main import create_app

BODY = {"property_name": "シティハウス東京新橋", "room": "712"}


async def fake_run(settings: Settings, emit: Any, prop: Property, wait: bool = False) -> None:
    await emit({"type": "state", "state": "running", "property": prop.spoken()})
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
        assert client.post("/test/start", json=BODY).status_code == 200
        assert ws.receive_json() == {
            "type": "state",
            "state": "running",
            "property": "シティハウス東京新橋の712号室",
        }
        assert ws.receive_json() == {
            "type": "transcript",
            "speaker": "ai",
            "text": "お忙しいところ",
        }

        assert client.post("/test/start", json=BODY).status_code == 409  # already running

        assert client.post("/test/stop").status_code == 200
        assert ws.receive_json() == {"type": "state", "state": "idle"}


def test_errors_are_reported_then_idle(client: TestClient) -> None:
    async def failing_run(
        settings: Settings, emit: Any, prop: Property, wait: bool = False
    ) -> None:
        raise ValueError("OPENAI_API_KEY is not set")

    console.run_factory = failing_run
    with client.websocket_connect("/test/ws") as ws:
        ws.receive_json()
        client.post("/test/start", json=BODY)
        assert ws.receive_json() == {
            "type": "error",
            "message": "ValueError: OPENAI_API_KEY is not set",
        }
        assert ws.receive_json() == {"type": "state", "state": "idle"}


def test_is_silent() -> None:
    assert is_silent(bytes(4800))
    assert not is_silent(b"\x00\x00\x01\x00")


def test_start_requires_a_property(client: TestClient) -> None:
    assert client.post("/test/start", json={"property_name": ""}).status_code == 422
    assert client.post("/test/start", json={"listing_code": "999"}).status_code == 404


def test_page_assets_are_served(client: TestClient) -> None:
    assert client.get("/test/static/test_console_app.js").status_code == 200
    assert client.get("/test/static/test_console.css").status_code == 200
    assert client.get("/test/static/secret.py").status_code == 404


def test_call_via_zoom_dials_and_starts_waiting(client: TestClient, monkeypatch) -> None:
    from app.calling import zoom_dial

    opened, waits = [], []

    async def waiting_run(settings: Settings, emit: Any, prop: Property, wait: bool = False):
        waits.append(wait)

    monkeypatch.setattr(zoom_dial.subprocess, "run", lambda cmd, check: opened.append(cmd))
    console.run_factory = waiting_run
    response = client.post("/test/start", json=BODY | {"dial_number": "090-0000-0000"})
    assert response.status_code == 200
    assert opened == [["open", "zoomphonecall://+819000000000"]]
    client.post("/test/stop")
    assert waits == [True]
    bad = client.post("/test/start", json=BODY | {"dial_number": "0037-633-13678"})
    assert bad.status_code == 422
