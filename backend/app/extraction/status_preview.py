"""Provisional answers while the call is still running (plan: /session/status).

Same rules and quote check as the final report, on the transcript so far. Shown as
"provisional" on the page; the report after the call is the real result.
"""

from typing import Any

from pydantic import BaseModel

from app.extraction.prompt import build_rules, format_transcript
from app.extraction.quote_check import check_quotes
from app.extraction.schema import Applications, Availability, ForeignApplicants
from app.transcript.transcript_log import Turn

IN_PROGRESS = """
The call is STILL IN PROGRESS. Use "not_asked" for questions not asked yet, and "unknown"
only when asked but unresolved. Keep notes very short.
"""


class StatusPreview(BaseModel):
    availability: Availability
    applications: Applications
    foreign_applicants: ForeignApplicants


def preview(turns: list[Turn], property_label: str, client: Any, model: str) -> StatusPreview:
    response = client.responses.parse(
        model=model,
        instructions=build_rules() + IN_PROGRESS,
        input=f"Property: {property_label}\n\nTranscript so far:\n{format_transcript(turns)}",
        text_format=StatusPreview,
    )
    agent_text = "\n".join(t.text for t in turns if t.speaker == "agent")
    return check_quotes(response.output_parsed, agent_text)
