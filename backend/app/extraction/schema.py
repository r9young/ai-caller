"""The JSON report for one call (plan.md section 8), plus follow-up items.

Value meanings: stated = the agent said it directly; inferred = interpreted from what
the agent said; unknown = asked but unresolved; not_asked = never asked.
All fields are required (OpenAI structured outputs); use "" / [] / null when empty.
"""

from typing import Literal

from pydantic import BaseModel

Source = Literal["stated", "inferred", "none"]
Confidence = Literal["high", "medium", "low"]


class _Answer(BaseModel):
    source: Source
    quote: str | None  # the agent's exact words supporting the value
    confidence: Confidence
    note: str


class Availability(_Answer):
    value: Literal["available", "unavailable", "unknown", "not_asked"]


class Applications(_Answer):
    value: Literal["none", "exists", "unknown", "not_asked"]


class ForeignApplicants(_Answer):
    value: Literal["accepted", "not_accepted", "conditional", "unknown", "not_asked"]


class AgentQuestion(BaseModel):
    at: str  # when in the call, mm:ss (from the transcript), to find it in the recording
    question: str  # what the agent asked (their words)
    ai_reply: str  # what the AI answered
    needs_follow_up: bool  # True if the AI promised the client will call back


class AgentMessage(BaseModel):
    what: str  # e.g. "agent's phone number", "agent's name", "documents needed"
    value: str  # as given, e.g. "03-6435-0195"
    quote: str  # the agent's words


class Viewing(BaseModel):
    agent_offered: bool  # the agent asked about / offered a viewing (内見)
    proposed_times: list[str]  # dates/times the agent proposed, in their words


class Report(BaseModel):
    property: str
    availability: Availability
    applications: Applications
    foreign_applicants: ForeignApplicants
    viewing: Viewing
    agent_questions: list[AgentQuestion]
    agent_messages: list[AgentMessage]  # things the agent gave to pass on (number, name…)
    operator_questions: list[str]  # private operator instructions used (step 7)
    follow_up_required: bool
    follow_up_reasons: list[str]  # in English, short
    summary: str  # 2-3 short sentences in English
