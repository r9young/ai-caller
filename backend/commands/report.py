"""`cli.py report [folder]`: write (or rewrite) the report for a saved call."""

import argparse
from pathlib import Path

from app.config import get_settings
from app.extraction.extractor import report_session
from commands.common import api_key, fail

ANSWERS = ("availability", "applications", "foreign_applicants")


def run(args: argparse.Namespace) -> int:
    settings = get_settings()
    sessions = sorted(
        p for p in settings.sessions_dir.glob("*") if (p / "transcript.jsonl").exists()
    )
    folder = Path(args.folder) if args.folder else (sessions[-1] if sessions else None)
    if folder is None or not (folder / "transcript.jsonl").exists():
        return fail("No saved call with a transcript found.")
    print(f"Writing the report for {folder.name} ...")
    report = report_session(folder, api_key(settings), settings.openai_report_model)
    for key in ANSWERS:
        a = getattr(report, key)
        print(f"  {key:19} {a.value:13} ({a.source}, {a.confidence})  {a.quote or ''}")
    for q in report.agent_questions:
        print(f"  agent asked: {q.question}{'  -> follow up' if q.needs_follow_up else ''}")
    print(f"  follow-up: {', '.join(report.follow_up_reasons) or 'none'}")
    print(f"  {report.summary}\nSaved: {folder / 'report.json'}")
    return 0


def register(sub: argparse._SubParsersAction) -> None:
    report = sub.add_parser("report", help="write the report for a saved call (default: newest)")
    report.add_argument("folder", nargs="?", help="session folder (default: the newest)")
    report.set_defaults(func=run)
