"""Browser test console routes (a stand-in until the real frontend, plan steps 11-17).

GET  /test           the page (HTML/CSS/JS in app/static/)
POST /test/start     start a call: {"property_name": ..., "room": ...} (409 if running)
POST /test/stop      stop it
WS   /test/ws        live events (state, transcript, levels, errors) as JSON
"""

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse

from app.api.call_start import StartRequest, start_call
from app.api.console_state import console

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
    "test_console_status.js",
    "test_console_app.js",
}

router = APIRouter(prefix="/test", tags=["test console"])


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
    start_call(request.app.state.settings, body)
    return {"status": "starting"}


@router.post("/stop")
async def stop() -> dict[str, str]:
    await console.stop()
    return {"status": "stopped"}


@router.websocket("/ws")
async def events(ws: WebSocket) -> None:
    await ws.accept()
    unsubscribe = console.bus.subscribe(ws.send_json)
    await ws.send_json(console.state)
    try:
        while True:
            await ws.receive_text()  # keep the connection open; the page sends nothing
    except WebSocketDisconnect:
        pass
    finally:
        unsubscribe()
