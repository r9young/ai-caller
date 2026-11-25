"""Refresh the provisional answers and use a current review to advance a quiet call."""

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from app.agent.conversation_loops import Emit
from app.agent.quiet_followup import QuietFollowup
from app.extraction.status_preview import QuietAction, preview
from app.transcript.transcript_log import TranscriptLog, Turn

CHECK_EVERY_S = 2.0
MIN_GAP_S = 15.0  # at most one update per 15 s (each one is a model call)


async def live_status(
    transcript: TranscriptLog,
    emit: Emit,
    property_label: str,
    model: str,
    make_client: Callable[[], Any],
    quiet: QuietFollowup | None = None,
) -> None:
    client, seen, last = None, 0, 0.0
    reviewed: list[Turn] = []
    action: QuietAction = "wait"
    handled = 0  # at most one unsolicited cue before new words from the agent
    while True:
        await asyncio.sleep(CHECK_EVERY_S)
        turns = transcript.turns
        agent_chars = sum(len(t.text) for t in turns if t.speaker == "agent")
        # The AI sometimes replies while the review is in flight. Re-evaluate that
        # changed conversation on a genuine lull, using the normal request throttle.
        needs_review = False
        if quiet:
            try:
                if quiet.router.ai_private:
                    handled = agent_chars  # handback has its own cue; wait for fresh agency speech
                elif agent_chars > handled and quiet.ready():
                    needs_review = turns != reviewed
                    if not needs_review and action != "wait":
                        handled = agent_chars
                        await quiet.say(action)
            except Exception:
                handled = agent_chars
                logging.getLogger(__name__).exception("Quiet-call follow-up failed")
        if (agent_chars == seen and not needs_review) or time.monotonic() - last < MIN_GAP_S:
            continue
        seen, last, reviewed, action = agent_chars, time.monotonic(), turns, "wait"
        try:
            client = client or make_client()
            status = await asyncio.to_thread(preview, turns, property_label, client, model)
        except Exception:
            reviewed = []  # retry a still-eligible quiet turn at the usual request interval
            continue  # provisional only: a failed update must never disturb the call
        action = status.quiet_action
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        display = status.model_dump(mode="json", exclude={"quiet_action", "permission_quote"})
        await emit({"type": "status", "status": display | {"updated_at": stamp}})
