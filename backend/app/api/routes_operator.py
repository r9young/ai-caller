"""Operator controls during a call (plan step 7).

POST /test/takeover {"on": true|false}   jump in / hand back to the AI
POST /test/ask      {"on": true|false}   hold: speak privately to the AI (only while jumped in)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.agent.call_router import CallRouter
from app.api.console_state import console

router = APIRouter(prefix="/test", tags=["operator"])


class Toggle(BaseModel):
    on: bool


def _router() -> CallRouter:
    r = console.router
    if r is None or not console.running:
        raise HTTPException(409, "No call is running.")
    if not r.enabled:
        raise HTTPException(409, "Jump in needs headphones as the listening device (no echo).")
    return r


@router.post("/takeover")
async def takeover(body: Toggle) -> dict[str, bool]:
    r = _router()
    await r.set_takeover(body.on)
    return {"takeover": r.takeover, "asking": r.asking}


@router.post("/ask")
async def ask(body: Toggle) -> dict[str, bool]:
    r = _router()
    if body.on and not r.takeover:
        raise HTTPException(409, "Jump in first; then you can ask the AI privately.")
    await r.set_asking(body.on)
    return {"takeover": r.takeover, "asking": r.asking}
