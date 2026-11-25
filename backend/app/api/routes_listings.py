"""Listings (per-call property information).

POST /listings/read   {"url": SUUMO link} -> the parsed listing (not saved yet)
POST /listings        a (checked/edited) listing -> saved
GET  /listings        saved listings, newest first
GET  /listings/{code} one saved listing
"""

import logging
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from openai import OpenAIError
from pydantic import BaseModel

from app.listings.ai_reader import read_notes
from app.listings.listing import Listing
from app.listings.listing_store import ListingStore
from app.listings.suumo_fetch import FetchError, fetch
from app.listings.suumo_parse import parse
from app.listings.suumo_url import NotASuumoListing, agency_code

router = APIRouter(prefix="/listings", tags=["listings"])


class ReadRequest(BaseModel):
    url: str


class ReadResponse(BaseModel):
    listing: Listing
    missing: list[str]
    ai_status: Literal["read", "unavailable"]


def store(request: Request) -> ListingStore:
    return ListingStore(request.app.state.settings.listings_dir)


@router.post("/read")
def read(body: ReadRequest, request: Request) -> ReadResponse:
    try:
        url, html = fetch(body.url)
    except (NotASuumoListing, FetchError) as e:
        raise HTTPException(400, str(e)) from e
    listing = parse(html, url)
    if not listing.name or not listing.code:
        raise HTTPException(422, "Could not read this page as a SUUMO listing.")
    requested_code = agency_code(url)
    if requested_code and listing.code != requested_code:
        raise HTTPException(422, "SUUMO returned a different listing code from the pasted link.")
    settings = request.app.state.settings
    status = "unavailable"
    if settings.openai_api_key:
        try:
            listing.page_notes = read_notes(listing, settings)
            status = "read"
        except (OpenAIError, ValueError):
            logging.getLogger(__name__).warning(
                "AI reading unavailable for listing %s", listing.code
            )
    return ReadResponse(listing=listing, missing=listing.missing(), ai_status=status)


@router.post("")
def save(listing: Listing, request: Request) -> Listing:
    if listing.missing():
        raise HTTPException(422, f"Please fill in: {', '.join(listing.missing())}")
    try:
        store(request).save(listing)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return listing


@router.get("")
def all_listings(request: Request) -> list[Listing]:
    return store(request).all()


@router.get("/{code}")
def one(code: str, request: Request) -> Listing:
    try:
        listing = store(request).load(code)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    if listing is None:
        raise HTTPException(404, "No saved listing with that code.")
    return listing
