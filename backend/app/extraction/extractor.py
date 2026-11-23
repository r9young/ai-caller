"""After the call: a text model reads the transcript and fills in the Report (strict JSON)."""

import json
from pathlib import Path
from typing import Any

from openai import OpenAI

from app.extraction.prompt import build_rules, format_transcript
from app.extraction.quote_check import check_quotes
from app.extraction.schema import Report
from app.transcript.transcript_log import Turn


def load_turns(folder: Path) -> list[Turn]:
    lines = (folder / "transcript.jsonl").read_text(encoding="utf-8").splitlines()
    return [Turn(**json.loads(line)) for line in lines if line.strip()]


def extract(turns: list[Turn], property_label: str, client: Any, model: str) -> Report:
    """`client` is an OpenAI client (or a stand-in with .responses.parse, for tests)."""
    response = client.responses.parse(
        model=model,
        instructions=build_rules(),
        input=f"Property: {property_label}\n\nTranscript:\n{format_transcript(turns)}",
        text_format=Report,
    )
    report: Report = response.output_parsed
    agent_text = "\n".join(t.text for t in turns if t.speaker == "agent")
    return check_quotes(report, agent_text)


def report_session(folder: Path, api_key: str, model: str, client: Any = None) -> Report:
    """Extract and save <folder>/report.json for a saved call."""
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    report = extract(
        load_turns(folder), meta.get("property", ""), client or OpenAI(api_key=api_key), model
    )
    (folder / "report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return report
