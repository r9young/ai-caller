"""Step 8: the report (with a stand-in for the OpenAI model; no network)."""

import json
from pathlib import Path
from types import SimpleNamespace as NS

from app.extraction.extractor import extract, report_session
from app.extraction.prompt import build_rules, format_transcript
from app.extraction.schema import Report
from app.transcript.transcript_log import Turn

TURNS = [
    Turn("ai", "こちらの物件は、まだ募集中でしょうか。", 0.0, ""),
    Turn("agent", "はい、まだ募集中です", 5.0, ""),
    Turn("system", "[info] something", 6.0, ""),
]


def answer(value: str, quote: str | None) -> dict:
    return {"value": value, "source": "stated", "quote": quote, "confidence": "high", "note": ""}


def report_dict(avail_quote: str | None) -> dict:
    return {
        "property": "ハイツの305号室",
        "availability": answer("available", avail_quote),
        "applications": answer("not_asked", None) | {"source": "none"},
        "foreign_applicants": answer("not_asked", None) | {"source": "none"},
        "viewing": {"agent_offered": False, "proposed_times": []},
        "agent_questions": [],
        "agent_messages": [],
        "operator_questions": [],
        "follow_up_required": False,
        "follow_up_reasons": [],
        "summary": "Available.",
    }


class FakeClient:
    def __init__(self, data: dict) -> None:
        self.calls: list[dict] = []
        self.responses = NS(parse=self._parse)
        self._data = data

    def _parse(self, **kwargs):
        self.calls.append(kwargs)
        return NS(output_parsed=Report.model_validate(self._data))


def test_transcript_for_the_model_has_speakers_and_skips_system_lines() -> None:
    text = format_transcript(TURNS)
    assert "AGENT: はい、まだ募集中です" in text and "AI: こちらの物件" in text
    assert "[info]" not in text
    assert "Only what the AGENT said counts as evidence" in build_rules()


def test_real_quotes_keep_their_confidence() -> None:
    client = FakeClient(report_dict("まだ募集中です"))
    report = extract(TURNS, "ハイツ", client, "gpt-x")
    assert report.availability.confidence == "high"
    assert client.calls[0]["model"] == "gpt-x"
    assert client.calls[0]["text_format"] is Report


def test_made_up_quotes_are_flagged() -> None:
    report = extract(TURNS, "ハイツ", FakeClient(report_dict("空いております")), "gpt-x")
    assert report.availability.confidence == "low"
    assert "Quote not found" in report.availability.note


def test_report_session_writes_report_json(tmp_path: Path) -> None:
    (tmp_path / "meta.json").write_text(json.dumps({"property": "ハイツの305号室"}))
    lines = [json.dumps(t.__dict__, ensure_ascii=False) for t in TURNS]
    (tmp_path / "transcript.jsonl").write_text("\n".join(lines), encoding="utf-8")
    report_session(tmp_path, "key", "gpt-x", client=FakeClient(report_dict("まだ募集中です")))
    saved = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert saved["availability"]["value"] == "available"
