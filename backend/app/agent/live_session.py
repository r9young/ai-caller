"""The connection to OpenAI Live. The rest of the app never touches the SDK directly.

- `send_audio(pcm)`        mic audio in (PCM16 / mono / 24 kHz)
- `say(text)`              give the Live model something to tell the agent now
- `add_instructions(text)` private developer instructions during the call
- `events()`               our simplified events out (see live_events.py)

How Live behaves (learned from testing gpt-live-1.1):
- Input audio must stream continuously, like an open phone line; send silence when there
  is nothing to send. With no input the model never speaks.
- Output audio also streams continuously (100 ms chunks); silence when the AI is quiet.
"""

import base64
import contextlib
from collections.abc import AsyncIterator
from typing import Any

from openai import AsyncOpenAI

from app.agent.live_config import LiveConfig, build_session_config
from app.agent.live_events import VoiceEvent, translate


class LiveSessionError(RuntimeError):
    pass


class LiveVoiceSession:
    def __init__(self, config: LiveConfig) -> None:
        if not config.api_key:
            raise ValueError("OPENAI_API_KEY is not set (add it to backend/.env).")
        self._config = config
        self._manager: Any = None
        self._conn: Any = None
        self.session_id: str | None = None

    async def __aenter__(self) -> "LiveVoiceSession":
        client = AsyncOpenAI(api_key=self._config.api_key)
        self._manager = client.live.connect()
        self._conn = await self._manager.__aenter__()
        try:
            await self._conn.session.start(session=build_session_config(self._config))
            async for event in self._conn:
                if event.type == "session.started":
                    self.session_id = getattr(event.session, "id", None)
                    break
                if event.type == "error":
                    raise LiveSessionError(f"{event.error.code}: {event.error.message}")
        except BaseException:
            await self._manager.__aexit__(None, None, None)
            raise
        return self

    async def __aexit__(self, *exc: object) -> None:
        if self._manager is None:
            return
        with contextlib.suppress(Exception):  # connection may already be gone
            await self._conn.session.close()
        await self._manager.__aexit__(*exc)
        self._manager = self._conn = None

    @property
    def _active(self) -> Any:
        if self._conn is None:
            raise RuntimeError("Live session is not connected (use `async with`).")
        return self._conn

    async def send_audio(self, pcm: bytes) -> None:
        await self._active.session.input_audio.append(audio=base64.b64encode(pcm).decode())

    async def say(self, text: str) -> None:
        """Give the Live model something to communicate to the agent now."""
        await self._active.session.commentary.append(content=text, delegation_id=None)

    async def add_instructions(self, text: str) -> None:
        """Private developer instructions (not spoken, kept in the conversation)."""
        await self._active.session.instructions.append(content=text, delegation_id=None)

    async def events(self) -> AsyncIterator[VoiceEvent]:
        async for raw in self._active:
            event = translate(raw)
            if event is not None:
                yield event
