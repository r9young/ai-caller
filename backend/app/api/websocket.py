"""WS /ws: live events in the plan's format (see events/plan_events.py)."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.console_state import console
from app.events.plan_events import PlanEvents

router = APIRouter(tags=["events"])


@router.websocket("/ws")
async def plan_events(ws: WebSocket) -> None:
    await ws.accept()
    mapper = PlanEvents()

    async def send(message: dict) -> None:
        for event in mapper.map(message):
            await ws.send_json(event)

    unsubscribe = console.bus.subscribe(send)
    await ws.send_json({"event": "state_changed", "state": console.state["state"]})
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        unsubscribe()
