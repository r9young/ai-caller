"""Live status during the call: provisional answers, throttled, never disturbing the call."""

import asyncio
from types import SimpleNamespace as NS

from app.agent import status_loop
from app.extraction.status_preview import StatusPreview, preview
from app.transcript.transcript_log import TranscriptLog, Turn


def answer(value: str, quote: str | None) -> dict:
    return {"value": value, "source": "stated", "quote": quote, "confidence": "high", "note": ""}


DATA = {
    "availability": answer("available", "まだ募集中です"),
    "applications": answer("not_asked", None),
    "foreign_applicants": answer("not_asked", None),
}


def test_preview_uses_the_same_rules_and_quote_check() -> None:
    calls = []

    def parse(**kw):
        calls.append(kw)
        return NS(output_parsed=StatusPreview.model_validate(DATA))

    turns = [Turn("agent", "はい、まだ募集中です", 1.0, "")]
    s = preview(turns, "ハイツ", NS(responses=NS(parse=parse)), "gpt-x")
    assert s.availability.value == "available" and s.availability.confidence == "high"
    assert "STILL IN PROGRESS" in calls[0]["instructions"]


def test_loop_updates_only_when_the_agent_said_something_new(monkeypatch) -> None:
    runs, sent = [], []
    monkeypatch.setattr(status_loop, "CHECK_EVERY_S", 0.01)
    monkeypatch.setattr(status_loop, "MIN_GAP_S", 0.0)
    monkeypatch.setattr(
        status_loop, "preview", lambda *a: runs.append(1) or StatusPreview.model_validate(DATA)
    )
    log = TranscriptLog()

    async def emit(m: dict) -> None:
        sent.append(m)

    async def run() -> None:
        task = asyncio.create_task(
            status_loop.live_status(log, emit, "ハイツ", "gpt-x", lambda: None)
        )
        await asyncio.sleep(0.1)  # nothing said yet -> no update
        log.add("agent", "まだ募集中です")
        await asyncio.sleep(0.1)  # one update
        task.cancel()

    asyncio.run(run())
    assert len(runs) == 1 and sent[0]["type"] == "status"
    assert (
        sent[0]["status"]["availability"]["value"] == "available"
        and sent[0]["status"]["updated_at"]
    )
