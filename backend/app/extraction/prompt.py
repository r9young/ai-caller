"""Instructions for the report model, and the transcript in a form it can quote from."""

from app.agent.questions import QUESTIONS
from app.transcript.transcript_log import Turn

SPEAKERS = {
    "ai": "AI",
    "ai_private": "AI-PRIVATE",  # said only to the client; the agent did not hear it
    "agent": "AGENT",
    "operator": "CLIENT",  # the client himself, after jumping into the call
}

RULES = """\
You read the transcript of a phone call in Japanese between an AI assistant (calling on
behalf of a client looking for a rental) and a real estate AGENT. Fill in the report.

Questions the AI asks: {questions}

Rules (most important first):
- Only what the AGENT said counts as evidence. Never use the AI's own words as evidence.
- CLIENT lines: the client himself joined the call and talked to the agent. AI-PRIVATE
  lines were said only to the client (the agent did not hear them); never treat them as
  part of the conversation with the agent. Speaker labels after the client joined are
  approximate (one shared microphone line), so judge by content.
- Never present unsupported information as confirmed. If the agent was vague or said they
  must check (確認します, 管理会社に確認が必要です), use "unknown", not a guess.
- source: "stated" = the agent said it directly; "inferred" = you interpreted it from
  what they said (explain in note); "none" = no evidence.
- quote: copy the agent's words EXACTLY from one AGENT line (a short substring is fine),
  or null if there is no supporting quote.
- An existing application (申込みが入っている) does not by itself mean unavailable.
- "conditional" for foreign applicants = accepted only with conditions (explain in note).
- agent_questions: every question the agent asked the AI (about the client, viewings,
  anything), with the AI's reply and `at` = the time of the question as mm:ss (the
  transcript shows seconds). Set needs_follow_up when the caller promised a later answer,
  including a callback. If some parts were answered, identify only what is still owed.
- agent_messages: everything the agent GAVE to pass on to the client (their name, phone
  number, email, documents needed, a message). value = exactly as given (fix obvious
  speech-to-text splitting of digits only if the AI's confirmation shows the digits).
- Include the agent's name, agency/branch and each usable contact they actually provided
  in agent_messages. Use the corrected spelling or digits when clarified. The client's
  mobile supplied for SMS, the client's email, and a listing's phone are not agent-provided
  contact details. A promise to send a LINE link is a message, not a received link.
- In the summary state where the agent agreed the client can send their profile, or what
  is still pending. A callback number alone does not establish a document destination.
  Record an offer to send a profile as an offer until delivery is confirmed. If the agent
  agreed to text a LINE link, mark follow_up_required and include "Awaiting LINE link
  by SMS" until receipt is confirmed. If no usable contact was obtained, record why
  if known. Record who agreed to check or respond; keep the viewing pending unless confirmed.
- operator_questions: the client's typed private instructions (CLIENT lines starting with
  "[instruction]"), as written. They were never heard by the agent.
- follow_up_required: true if anything is unknown, any question needs a call back, or a
  viewing was offered. follow_up_reasons: short English reasons.
- Write note, follow_up_reasons and summary in English; keep quotes in Japanese.
"""


def build_rules() -> str:
    questions = "; ".join(f"{q.key} = {q.ja}" for q in QUESTIONS)
    return RULES.format(questions=questions)


def format_transcript(turns: list[Turn]) -> str:
    lines = [
        f"[{t.start_s:6.1f}s] {SPEAKERS[t.speaker]}: {t.text}"
        for t in turns
        if t.speaker in SPEAKERS
    ]
    return "\n".join(lines)
