"""Provisional answers while the call is still running (plan: /session/status).

Same rules and quote check as the final report, on the transcript so far. Shown as
"provisional" on the page; the report after the call is the real result.
"""

from typing import Any, Literal

from pydantic import BaseModel

from app.extraction.prompt import build_rules, format_transcript
from app.extraction.quote_check import check_quotes
from app.extraction.schema import Applications, Availability, ForeignApplicants
from app.transcript.transcript_log import Turn

IN_PROGRESS = """
The call is STILL IN PROGRESS. Use "not_asked" for questions not asked yet, and "unknown"
only when asked but unresolved. Keep notes very short.

Select quiet_action for the hypothetical moment when neither side has spoken for
eight seconds after the transcript ends. The runtime will check the actual silence.
Use only public AI and AGENT turns for this decision. Choose "wait" before the agent
agrees to talk and the caller identifies the property. A greeting before the opening
does not grant permission. Also choose "wait" for an outstanding agency question,
an unfinished thought, a hold, checking something on the line, dictation, a refusal,
a contact request awaiting its answer, an agreed document destination, or a farewell.
After permission and the listing introduction, if the last caller turn asks an ordinary
listing question (e.g. 「まだ募集中でしょうか」) and a profile has not been offered,
select "offer_profile" for that pause. The same applies when a listening acknowledgment
such as 「なるほど」 lets the caller continue an introduction. If a contact offer has
already been made, 「なるほど」 alone means wait; a clear yes to email means "ask_email".
The caller can introduce the tenant and offer email without repeating the listing question.
Example: AI「お時間よろしいでしょうか」
AGENT「はい、どうぞ」 AI「サンプルハイツについてです。まだ募集中でしょうか」
followed by eight seconds of silence: quiet_action="offer_profile", permission_quote="はい、どうぞ".
The availability value is still "unknown". When the AI's last turn fully answers
an agency question and the profile offer is still open, select "offer_profile" even
if the answer already included a tenant fact. For example, after 「どなたが入居される
のですか」「ご本人お一人で入居予定です」, the question has been answered. The next
step is "offer_profile". An agent who will check with the owner and call back later
has left the document destination open. Select "offer_profile" when this happens and
the profile has not yet been offered. Choose "ask_email" after the agent accepts
email and the caller still needs to ask for their address. Choose "arrange_line" if
the agent chooses LINE and still needs to be asked to text the link. Choose
"ask_alternative" if email and LINE are unavailable and the next step is to ask for
another method or the offered callback number. Once a destination or LINE-by-SMS
arrangement is confirmed, choose "wait". Never repeat a request awaiting an answer.
For every action except "wait", copy into permission_quote the exact AGENT words
after the opening that invited the caller to proceed or engaged with the listing.
If uncertain, choose "wait" and use null for permission_quote.
"""

QuietAction = Literal["wait", "offer_profile", "ask_email", "arrange_line", "ask_alternative"]


class StatusPreview(BaseModel):
    availability: Availability
    applications: Applications
    foreign_applicants: ForeignApplicants
    quiet_action: QuietAction
    permission_quote: str | None


def preview(turns: list[Turn], property_label: str, client: Any, model: str) -> StatusPreview:
    response = client.responses.parse(
        model=model,
        instructions=build_rules() + IN_PROGRESS,
        input=f"Property: {property_label}\n\nTranscript so far:\n{format_transcript(turns)}",
        text_format=StatusPreview,
    )
    agent_text = "\n".join(t.text for t in turns if t.speaker == "agent")
    status = check_quotes(response.output_parsed, agent_text)
    opener = next((i for i, turn in enumerate(turns) if turn.speaker == "ai"), len(turns))
    quote = (status.permission_quote or "").strip()
    if not quote or not any(t.speaker == "agent" and quote in t.text for t in turns[opener + 1 :]):
        status.quiet_action = "wait"
    return status
