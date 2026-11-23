"""During the call: refresh the provisional answers when the agent has said something new."""

import asyncio
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from app.agent.conversation_loops import Emit
from app.extraction.status_preview import preview
from app.transcript.transcript_log import TranscriptLog

CHECK_EVERY_S = 2.0
MIN_GAP_S = 15.0  # at most one update per 15 s (each one is a model call)


async def live_status(
    transcript: TranscriptLog,
    emit: Emit,
    property_label: str,
    model: str,
    make_client: Callable[[], Any],
) -> None:
    client, seen, last = None, 0, 0.0
    while True:
        await asyncio.sleep(CHECK_EVERY_S)
        turns = transcript.turns
        agent_chars = sum(len(t.text) for t in turns if t.speaker == "agent")
        if agent_chars == seen or time.monotonic() - last < MIN_GAP_S:
            continue
        seen, last = agent_chars, time.monotonic()
        client = client or make_client()
        try:
            status = await asyncio.to_thread(preview, turns, property_label, client, model)
        except Exception:
            continue  # provisional only: a failed update must never disturb the call
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        await emit(
            {"type": "status", "status": status.model_dump(mode="json") | {"updated_at": stamp}}
        )
