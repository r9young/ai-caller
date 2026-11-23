"""Safety check: every quote in the report must really be in what the AGENT said.

A quote that isn't found is flagged (confidence lowered, note added), so a mistake by the
report model stays visible instead of looking like evidence.
"""

import re

from app.extraction.schema import Report

_PUNCT = re.compile(r"[\s、。,.!?！？「」…ー]")


def _norm(text: str) -> str:
    return _PUNCT.sub("", text)


def check_quotes(report: Report, agent_text: str) -> Report:
    haystack = _norm(agent_text)
    for answer in (report.availability, report.applications, report.foreign_applicants):
        if answer.quote and _norm(answer.quote) not in haystack:
            answer.confidence = "low"
            answer.note = (answer.note + " [Quote not found in the agent's words.]").strip()
    return report
