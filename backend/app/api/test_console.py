"""Browser test console routes (a stand-in until the real frontend, plan steps 11-17).

GET  /test           the page (HTML/CSS/JS in app/static/)
POST /test/start     start a call: {"property_name": ..., "room": ...} (409 if running)
POST /test/stop      stop it
WS   /test/ws        live events (state, transcript, levels, errors) as JSON
"""

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from app.agent.questions import Property
from app.api.console_state import console
from app.calling import zoom_dial
from app.calling.phone_number import BadNumber
from app.listings.listing_store import ListingStore

STATIC = Path(__file__).resolve().parent.parent / "static"
ASSETS = {
    "test_console.css",
    "test_console_view.js",
    "test_console_listing.js",
    "test_console_dial.js",
    "test_console_report.js",
    "test_console_operator.js",
    "test_console_history.js",
    "test_console_followups.js",
    "test_console_app.js",
}

router = APIRouter(prefix="/test", tags=["test console"])


class StartRequest(BaseModel):
    property_name: str = Field(default="", max_length=100)
    room: str = Field(default="", max_length=20)
    listing_code: str = Field(default="", max_length=40)
    dial_number: str = Field(default="", max_length=30)  # set: Zoom dials, AI waits for answer


NO_CACHE = {"Cache-Control": "no-store"}  # always the latest page and scripts


@router.get("", response_class=HTMLResponse, include_in_schema=False)
def page() -> HTMLResponse:
    return HTMLResponse(
        (STATIC / "test_console.html").read_text(encoding="utf-8"), headers=NO_CACHE
    )


@router.get("/static/{name}", include_in_schema=False)
def asset(name: str) -> FileResponse:
    if name not in ASSETS:
        raise HTTPException(404)
    return FileResponse(STATIC / name, headers=NO_CACHE)


@router.post("/start")
async def start(body: StartRequest, request: Request) -> dict[str, str]:
    if console.running:
        raise HTTPException(409, "A conversation is already running.")
    settings = request.app.state.settings
    if body.listing_code:
        listing = ListingStore(settings.listings_dir).load(body.listing_code)
        if listing is None:
            raise HTTPException(404, "No saved listing with that code.")
        prop = Property.from_listing(listing)
    elif body.property_name.strip():
        prop = Property(name=body.property_name.strip(), room=body.room.strip())
    else:
        raise HTTPException(422, "Choose a saved property or enter a property name.")
    if body.dial_number:
        try:
            zoom_dial.dial(body.dial_number)
        except BadNumber as e:
            raise HTTPException(422, str(e)) from e
    console.start(settings, prop, wait_for_answer=bool(body.dial_number))
    return {"status": "starting"}


@router.post("/stop")
async def stop() -> dict[str, str]:
    await console.stop()
    return {"status": "stopped"}


@router.websocket("/ws")
async def events(ws: WebSocket) -> None:
    await ws.accept()
    console.clients.add(ws)
    await ws.send_json(console.state)
    try:
        while True:
            await ws.receive_text()  # keep the connection open; the page sends nothing
    except WebSocketDisconnect:
        pass
    finally:
        console.clients.discard(ws)
