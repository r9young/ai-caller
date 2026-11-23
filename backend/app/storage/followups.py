"""Which of a call's open questions are done: sessions/<id>/followups.json.

A question is "open" when the report says the AI promised a call back
(agent_questions[i].needs_follow_up) and it hasn't been resolved here yet.
"""

import json
from pathlib import Path
from typing import Any


def _path(folder: Path) -> Path:
    return folder / "followups.json"


def resolved(folder: Path) -> dict[str, dict[str, Any]]:
    """{question index (as text): {"answer": ..., "how": "booklet" | "called" | "done"}}"""
    try:
        return json.loads(_path(folder).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def resolve(folder: Path, index: int, how: str, answer: str = "") -> None:
    done = resolved(folder)
    done[str(index)] = {"answer": answer, "how": how}
    _path(folder).write_text(json.dumps(done, ensure_ascii=False, indent=2), encoding="utf-8")


def open_questions(report: dict[str, Any], folder: Path) -> list[dict[str, Any]]:
    done = resolved(folder)
    return [
        {"index": i, **q}
        for i, q in enumerate(report.get("agent_questions", []))
        if q.get("needs_follow_up") and str(i) not in done
    ]
