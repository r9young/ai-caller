"""Past calls (plan step 10).

GET /sessions                    saved calls, newest first (with results at a glance)
GET /sessions/{id}/report        report.json
GET /sessions/{id}/transcript    transcript turns
GET /sessions/{id}/audio         the mixed recording (audio.wav)
"""

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from app.storage.session_index import list_sessions, session_path

router = APIRouter(prefix="/sessions", tags=["past calls"])


def _folder(request: Request, session_id: str) -> Path:
    folder = session_path(request.app.state.settings.sessions_dir, session_id)
    if folder is None:
        raise HTTPException(404, "No saved call with that id.")
    return folder


def _file(folder: Path, name: str) -> Path:
    path = folder / name
    if not path.exists():
        raise HTTPException(404, f"This call has no {name}.")
    return path


@router.get("")
def all_sessions(request: Request) -> list[dict[str, Any]]:
    return list_sessions(request.app.state.settings.sessions_dir)


@router.get("/{session_id}/report")
def report(session_id: str, request: Request) -> dict[str, Any]:
    path = _file(_folder(request, session_id), "report.json")
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/{session_id}/transcript")
def transcript(session_id: str, request: Request) -> list[dict[str, Any]]:
    lines = _file(_folder(request, session_id), "transcript.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in lines.splitlines() if line.strip()]


@router.get("/{session_id}/audio")
def audio(session_id: str, request: Request) -> FileResponse:
    return FileResponse(_file(_folder(request, session_id), "audio.wav"), media_type="audio/wav")
