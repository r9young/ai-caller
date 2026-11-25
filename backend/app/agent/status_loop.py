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
MIN_GAP_S = 15.0  # throttle routine reviews and failed requests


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
    prepared_for = 0
    while True:
        await asyncio.sleep(CHECK_EVERY_S)
        turns = transcript.turns
        agent_chars = sum(len(t.text) for t in turns if t.speaker == "agent")
        # The caller may finish its answer after the last review was requested.
        needs_review = False
        if quiet:
            try:
                if quiet.router.ai_private:
                    handled = agent_chars  # handback has its own cue; wait for fresh agency speech
                elif agent_chars > handled:
                    if turns != reviewed:
                        needs_review = quiet.ready(preparing=True)
                    elif action != "wait" and quiet.ready():
                        handled = agent_chars
                        await quiet.say(action)
            except Exception:
                handled = agent_chars
                logging.getLogger(__name__).exception("Quiet-call follow-up failed")
        if agent_chars == seen and not needs_review:
            continue
        # Allow one early review of the caller's updated reply per agency turn.
        # Delivery still needs the full silence interval and the same transcript.
        if needs_review and reviewed and agent_chars == seen and prepared_for != agent_chars:
            prepared_for = agent_chars
        elif time.monotonic() - last < MIN_GAP_S:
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
