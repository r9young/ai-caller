"""Starting a call, shared by POST /test/start and POST /session/start."""

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.agent.questions import Property
from app.api.console_state import console
from app.calling import zoom_dial
from app.calling.phone_number import BadNumber
from app.config import Settings
from app.listings.listing_store import ListingStore


class StartRequest(BaseModel):
    property_name: str = Field(default="", max_length=100)
    room: str = Field(default="", max_length=20)
    listing_code: str = Field(default="", max_length=40)
    dial_number: str = Field(default="", max_length=30)  # set: Zoom dials, AI waits for answer


def _property(settings: Settings, body: StartRequest) -> Property:
    if body.listing_code:
        listing = ListingStore(settings.listings_dir).load(body.listing_code)
        if listing is None:
            raise HTTPException(404, "No saved listing with that code.")
        return Property.from_listing(listing)
    if body.property_name.strip():
        return Property(name=body.property_name.strip(), room=body.room.strip())
    raise HTTPException(422, "Choose a saved property or enter a property name.")


def start_call(settings: Settings, body: StartRequest) -> None:
    if console.running:
        raise HTTPException(409, "A conversation is already running.")
    prop = _property(settings, body)
    if body.dial_number:
        try:
            zoom_dial.dial(body.dial_number)
        except BadNumber as e:
            raise HTTPException(422, str(e)) from e
    console.start(settings, prop, wait_for_answer=bool(body.dial_number))
