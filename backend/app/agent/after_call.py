"""After a call is saved: write the report and send it to the test page."""

import asyncio
from pathlib import Path

from app.agent.conversation_loops import Emit
from app.config import Settings
from app.extraction.extractor import report_session


async def report_after_call(settings: Settings, folder: Path, emit: Emit) -> None:
    if not (folder / "transcript.jsonl").read_text(encoding="utf-8").strip():
        return  # nothing was said (e.g. no answer)
    await emit({"type": "info", "message": "Writing the report…"})
    key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else ""
    try:
        report = await asyncio.to_thread(report_session, folder, key, settings.openai_report_model)
    except Exception as e:  # a failed report must not lose the saved call
        await emit({"type": "error", "message": f"Report failed: {type(e).__name__}: {e}"})
        return
    await emit({"type": "report", "folder": folder.name, "report": report.model_dump(mode="json")})
