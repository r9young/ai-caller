"""Step 10: /session/* API and WS /ws, with a fake call (no audio, no network)."""

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.console_state import console
from app.config import Settings
from app.main import create_app

BODY = {"property_name": "ハイツ", "room": "305"}


async def fake_call(settings: Any, emit: Any, prop: Any, wait: bool, router: Any) -> None:
    router.live, router.emit = None, emit  # as the real call does
    await emit({"type": "state", "state": "running"})
    await emit({"type": "transcript", "speaker": "agent", "text": "まだ募集中です"})
    await emit({"type": "status", "status": {"availability": {"value": "available"}}})
    await asyncio.Event().wait()


@pytest.fixture
def client():
    console.run_factory = fake_call
    with TestClient(create_app(Settings(_env_file=None))) as c:
        yield c
    console.task, console.router, console.status = None, None, None
    console.state = {"type": "state", "state": "idle"}


def test_session_flow_and_plan_events(client: TestClient) -> None:
    assert client.post("/session/pause").status_code == 409  # no call yet
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json() == {"event": "state_changed", "state": "idle"}
        assert client.post("/session/start", json=BODY).json() == {"status": "starting"}
        assert ws.receive_json() == {"event": "state_changed", "state": "running"}
        assert ws.receive_json()["event"] == "transcript_turn"
        assert ws.receive_json()["event"] == "status_updated"

        status = client.get("/session/status").json()
        assert status["state"] == "running"
        assert status["provisional"] == {"availability": {"value": "available"}}
        assert client.post("/session/pause").json()["paused"] is True
        assert client.post("/session/resume").json()["paused"] is False
        assert client.post("/session/instruction", json={"text": "ペット可か聞いて"}).json() == {
            "sent": 1
        }
        assert client.post("/session/start", json=BODY).status_code == 409  # already running
        assert client.post("/session/end").json() == {"status": "ended"}
        assert ws.receive_json()["event"] == "operator_instruction_used"
