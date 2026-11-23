"""Find saved calls (sessions/<id>/) and summarise them for the past-calls list."""

import json
import re
from pathlib import Path
from typing import Any

from app.storage.followups import open_questions

_ID = re.compile(r"^[\w\-]{1,120}$", re.UNICODE)  # folder names we create (no slashes/dots)


def session_path(root: Path, session_id: str) -> Path | None:
    """The folder for `session_id`, or None if the id is invalid or unknown."""
    if not _ID.match(session_id):
        return None
    folder = root / session_id
    return folder if folder.is_dir() and folder.parent == root else None


def _read(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def summarise(folder: Path) -> dict[str, Any]:
    meta, report = _read(folder / "meta.json"), _read(folder / "report.json")
    results = {
        k: report[k]["value"]
        for k in ("availability", "applications", "foreign_applicants")
        if isinstance(report.get(k), dict)
    }
    return {
        "id": folder.name,
        "property": meta.get("property", ""),
        "started_at": meta.get("started_at", ""),
        "turns": meta.get("turns"),
        "has_report": bool(report),
        "has_audio": (folder / "audio.wav").exists(),
        "results": results,
        "summary": report.get("summary", ""),
        "open_questions": len(open_questions(report, folder)),
        "agency_phone": ((meta.get("listing") or {}).get("agency") or {}).get("phone", ""),
        "follow_up_required": report.get("follow_up_required"),
    }


def list_sessions(root: Path) -> list[dict[str, Any]]:
    """Newest first."""
    if not root.is_dir():
        return []
    folders = [p for p in root.iterdir() if p.is_dir() and (p / "meta.json").exists()]
    return [summarise(p) for p in sorted(folders, key=lambda p: p.name, reverse=True)]
