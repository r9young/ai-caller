"""The plan's session API (plan.md section 2), on top of the same call engine as /test.

POST /session/start        {"listing_code" | "property_name"+"room", "dial_number"?}
POST /session/pause        AI holds back            POST /session/resume   AI continues
POST /session/end          stop the call (saved; the report follows)
POST /session/instruction  {"text": ...} private instruction for the AI
GET  /session/status       call state, operator mode, provisional answers so far
"""

from typing import Any

from fastapi import APIRouter, HTTPException, Request

from app.agent.operator_actions import instruct, set_paused
from app.api.call_start import StartRequest, start_call
from app.api.console_state import console
from app.api.routes_operator import Instruction

router = APIRouter(prefix="/session", tags=["session"])


def _running():
    if console.router is None or not console.running:
        raise HTTPException(409, "No call is running.")
    return console.router


@router.post("/start")
async def start(body: StartRequest, request: Request) -> dict[str, str]:
    start_call(request.app.state.settings, body)
    return {"status": "starting"}


@router.post("/pause")
async def pause() -> dict[str, bool]:
    r = _running()
    await set_paused(r, True)
    return r.mode()


@router.post("/resume")
async def resume() -> dict[str, bool]:
    r = _running()
    await set_paused(r, False)
    return r.mode()


@router.post("/end")
async def end() -> dict[str, str]:
    await console.stop()
    return {"status": "ended"}


@router.post("/instruction")
async def instruction(body: Instruction) -> dict[str, int]:
    r = _running()
    await instruct(r, body.text.strip())
    return {"sent": len(r.instructions)}


@router.get("/status")
def status() -> dict[str, Any]:
    r = console.router
    return {
        "state": console.state.get("state", "idle"),
        "mode": r.mode() if r and console.running else None,
        "provisional": console.status,  # null until the first update during a call
    }
