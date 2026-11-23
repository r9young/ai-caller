"""Open questions after a call, and resolving them.

GET  /sessions/{id}/followups               open + resolved questions, agency phone
POST /sessions/{id}/followups/{index}       {"how": "booklet"|"called"|"done",
                                             "topic": ..., "answer": ...}
     how=booklet also adds topic/answer to the answer booklet (the AI knows it next time)
POST /booklet/items                         {"topic", "answer"}: add to the booklet directly
"""

import json
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.routes_sessions import _folder
from app.booklet.booklet_writer import add_item
from app.storage.followups import open_questions, resolve, resolved

router = APIRouter(tags=["follow-ups"])


class Resolve(BaseModel):
    how: Literal["booklet", "called", "done"]
    topic: str = Field(default="", max_length=60)
    answer: str = Field(default="", max_length=300)


class NewItem(BaseModel):
    topic: str = Field(min_length=1, max_length=60)
    answer: str = Field(min_length=1, max_length=300)


@router.get("/sessions/{session_id}/followups")
def followups(session_id: str, request: Request) -> dict[str, Any]:
    folder = _folder(request, session_id)
    report_path, meta_path = folder / "report.json", folder / "meta.json"
    report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    agency = (meta.get("listing") or {}).get("agency") or {}
    return {
        "open": open_questions(report, folder),
        "resolved": resolved(folder),
        "agency_name": agency.get("name", ""),
        "agency_phone": agency.get("phone", ""),
    }


@router.post("/sessions/{session_id}/followups/{index}")
def resolve_one(session_id: str, index: int, body: Resolve, request: Request) -> dict[str, str]:
    folder = _folder(request, session_id)
    if body.how == "booklet":
        if not (body.topic.strip() and body.answer.strip()):
            raise HTTPException(422, "Topic and answer are needed to add it to the booklet.")
        add_item(request.app.state.settings.booklet_path, body.topic.strip(), body.answer.strip())
    resolve(folder, index, body.how, body.answer.strip())
    return {"status": "resolved", "how": body.how}


@router.post("/booklet/items")
def add_to_booklet(body: NewItem, request: Request) -> dict[str, int]:
    booklet = add_item(
        request.app.state.settings.booklet_path, body.topic.strip(), body.answer.strip()
    )
    return {"items": len(booklet.items)}
