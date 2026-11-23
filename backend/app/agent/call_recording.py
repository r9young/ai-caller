"""Saves one call: transcript, both audio sides, a mixed recording, and meta.json."""

import time
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from app.agent.questions import Property
from app.audio.mixdown import mixdown
from app.audio.recorder import CallRecorder
from app.storage.session_store import new_session_dir, write_json
from app.transcript.transcript_log import TranscriptLog

Emit = Callable[[dict[str, Any]], Awaitable[None]]
SAVE_EVERY_S = 2.0  # transcript is re-saved during the call, so a crash loses little


class CallRecording:
    def __init__(self, sessions_dir: Path, prop: Property, meta: dict[str, Any]) -> None:
        self.folder = new_session_dir(sessions_dir, prop.spoken())
        self.transcript = TranscriptLog()
        self.audio = CallRecorder(self.folder)
        listing = prop.listing.model_dump(mode="json") if prop.listing else None
        self._meta = {"property": prop.spoken(), "listing": listing, **meta}
        self._meta["started_at"] = datetime.now().astimezone().isoformat()
        self._closed = False
        self._saved_at = 0.0
        write_json(self.folder / "meta.json", self._meta)  # written at the start, too

    def wrap(self, emit: Emit) -> Emit:
        """An emit that also records transcript and notes before passing messages on."""

        async def recording_emit(message: dict[str, Any]) -> None:
            kind = message.get("type")
            if kind == "transcript":
                self.transcript.add(message["speaker"], message["text"])
            elif kind in ("info", "error"):
                self.transcript.add("system", f"[{kind}] {message['message']}")
            if (
                kind in ("transcript", "info", "error")
                and time.monotonic() - self._saved_at > SAVE_EVERY_S
            ):
                self._saved_at = time.monotonic()
                self.transcript.write(self.folder)
            await emit(message)

        return recording_emit

    def close(self) -> Path:
        """Write everything to the folder (safe to call twice)."""
        if not self._closed:
            self._closed = True
            self.audio.close()
            self.transcript.write(self.folder)
            mixdown([self.audio.agent_path, self.audio.ai_path], self.folder / "audio.wav")
            self._meta["ended_at"] = datetime.now().astimezone().isoformat()
            self._meta["turns"] = len(self.transcript.turns)
            write_json(self.folder / "meta.json", self._meta)
        return self.folder
