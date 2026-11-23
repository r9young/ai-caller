"""State behind the test console: the running conversation and the connected browsers."""

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import WebSocket

from app.agent.call_router import CallRouter
from app.agent.conversation import VoiceConversation
from app.agent.questions import Property
from app.config import Settings

Emit = Callable[[dict[str, Any]], Awaitable[None]]
# Builds the conversation coroutine; replaceable in tests.
RunFactory = Callable[..., Awaitable[None]]  # (settings, emit, prop, wait_for_answer, router)


def default_run(
    settings: Settings,
    emit: Emit,
    prop: Property,
    wait_for_answer: bool = False,
    router: CallRouter | None = None,
) -> Awaitable[None]:
    return VoiceConversation(settings, emit, prop, wait_for_answer, router).run()


class Console:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self.task: asyncio.Task[None] | None = None
        self.state: dict[str, Any] = {"type": "state", "state": "idle"}
        self.run_factory: RunFactory = default_run
        self.router: CallRouter | None = None  # operator controls of the running call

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

    async def _run(self, settings: Settings, prop: Property, wait_for_answer: bool) -> None:
        try:
            await self.run_factory(settings, self.broadcast, prop, wait_for_answer, self.router)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            await self.broadcast({"type": "error", "message": f"{type(e).__name__}: {e}"})
        finally:
            self.router = None
            await self.broadcast({"type": "state", "state": "idle"})

    def start(self, settings: Settings, prop: Property, wait_for_answer: bool = False) -> None:
        self.router = CallRouter()
        self.task = asyncio.create_task(self._run(settings, prop, wait_for_answer))

    async def stop(self) -> None:
        if self.task is not None:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
            self.task = None


console = Console()
