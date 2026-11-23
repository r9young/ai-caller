"""Step 9: event bus and the plan's WebSocket events."""

import asyncio

from app.events.event_bus import EventBus
from app.events.plan_events import PlanEvents


def test_bus_delivers_and_drops_broken_subscribers() -> None:
    bus, got = EventBus(), []

    async def good(m: dict) -> None:
        got.append(m)

    async def broken(m: dict) -> None:
        raise RuntimeError("closed")

    unsubscribe = bus.subscribe(good)
    bus.subscribe(broken)
    asyncio.run(bus.publish({"type": "x"}))
    asyncio.run(bus.publish({"type": "y"}))  # broken one was removed, no error
    unsubscribe()
    asyncio.run(bus.publish({"type": "z"}))
    assert got == [{"type": "x"}, {"type": "y"}]


def test_plan_event_names() -> None:
    p = PlanEvents()
    assert p.map({"type": "state", "state": "running"}) == [
        {"event": "state_changed", "state": "running"}
    ]
    turn = p.map({"type": "transcript", "speaker": "agent", "text": "はい"})[0]
    assert turn["event"] == "transcript_turn" and turn["text"] == "はい" and turn["timestamp"]
    note = {"type": "transcript", "speaker": "operator", "text": "[instruction] ペット可か聞いて"}
    assert p.map(note) == [{"event": "operator_instruction_used", "text": "ペット可か聞いて"}]
    assert p.map({"type": "level", "mic": 0.0, "ai": 0.2}) == [{"event": "ai_speaking"}]
    assert p.map({"type": "level", "mic": 0.0, "ai": 0.3}) == []  # still speaking: no repeat
    assert p.map({"type": "level", "mic": 0.1, "ai": 0.0}) == [
        {"event": "ai_stopped"},
        {"event": "agent_speaking"},
    ]
    assert p.map({"type": "report", "folder": "f1", "report": {}}) == [
        {"event": "report_ready", "session_id": "f1"}
    ]
    assert p.map({"type": "status", "status": {"a": 1}}) == [
        {"event": "status_updated", "status": {"a": 1}}
    ]
    assert p.map({"type": "error", "message": "boom"}) == [{"event": "error", "message": "boom"}]
    assert p.map({"type": "info", "message": "x"}) == []
