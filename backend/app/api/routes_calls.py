"""POST /calls/dial {"number": ...}: have Zoom dial (the AI is started separately)."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.calling import zoom_dial
from app.calling.phone_number import BadNumber

router = APIRouter(prefix="/calls", tags=["calls"])


class DialRequest(BaseModel):
    number: str = Field(min_length=3, max_length=30)


@router.post("/dial")
def dial(body: DialRequest) -> dict[str, str]:
    try:
        link = zoom_dial.dial(body.number)
    except BadNumber as e:
        raise HTTPException(422, str(e)) from e
    return {"status": "dialing", "number": link.removeprefix("zoomphonecall://")}
