"""Browser test console: a small page to start/stop a live voice conversation.

    GET  /test         the page
    POST /test/start   start a conversation (409 if one is already running)
    POST /test/stop    stop it
    WS   /test/ws      live events (state, transcript, levels, errors) as JSON

A stand-in until the real frontend (plan steps 11-17). Audio stays in the backend; the
page only sends commands and shows events.
"""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

from app.agent.conversation import VoiceConversation
from app.config import Settings

PAGE = Path(__file__).resolve().parent.parent / "static" / "test_console.html"

# Builds the conversation coroutine; replaceable in tests.
RunFactory = Callable[[Settings, Callable[[dict[str, Any]], Awaitable[None]]], Awaitable[None]]


def default_run(settings: Settings, emit: Callable[[dict[str, Any]], Awaitable[None]]):
    return VoiceConversation(settings, emit).run()


class Console:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self.task: asyncio.Task[None] | None = None
        self.state: dict[str, Any] = {"type": "state", "state": "idle"}
        self.run_factory: RunFactory = default_run

    @property
    def running(self) -> bool:
        return self.task is not None and not self.task.done()

    async def broadcast(self, message: dict[str, Any]) -> None:
        if message.get("type") == "state":
            self.state = message
        for ws in list(self.clients):
            try:
                await ws.send_json(message)
            except Exception:
                self.clients.discard(ws)

    async def _run(self, settings: Settings) -> None:
        try:
            await self.run_factory(settings, self.broadcast)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            await self.broadcast({"type": "error", "message": f"{type(e).__name__}: {e}"})
        finally:
            await self.broadcast({"type": "state", "state": "idle"})

    def start(self, settings: Settings) -> None:
        self.task = asyncio.create_task(self._run(settings))

    async def stop(self) -> None:
        if self.task is not None:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
            self.task = None


console = Console()
router = APIRouter(prefix="/test", tags=["test console"])


@router.get("", response_class=HTMLResponse, include_in_schema=False)
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


@router.post("/start")
async def start(request: Request) -> dict[str, str]:
    if console.running:
        raise HTTPException(409, "A conversation is already running.")
    console.start(request.app.state.settings)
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
