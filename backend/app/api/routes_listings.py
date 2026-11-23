"""Listings (per-call property information).

POST /listings/read   {"url": SUUMO link} -> the parsed listing (not saved yet)
POST /listings        a (checked/edited) listing -> saved
GET  /listings        saved listings, newest first
GET  /listings/{code} one saved listing
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.listings.listing import Listing
from app.listings.listing_store import ListingStore
from app.listings.suumo_fetch import FetchError, fetch
from app.listings.suumo_parse import parse
from app.listings.suumo_url import NotASuumoListing

router = APIRouter(prefix="/listings", tags=["listings"])


class ReadRequest(BaseModel):
    url: str


class ReadResponse(BaseModel):
    listing: Listing
    missing: list[str]


def store(request: Request) -> ListingStore:
    return ListingStore(request.app.state.settings.listings_dir)


@router.post("/read")
def read(body: ReadRequest) -> ReadResponse:  # sync: runs in a worker thread (network I/O)
    try:
        url, html = fetch(body.url)
    except (NotASuumoListing, FetchError) as e:
        raise HTTPException(400, str(e)) from e
    listing = parse(html, url)
    if not listing.name:
        raise HTTPException(422, "Could not read this page as a SUUMO listing.")
    return ReadResponse(listing=listing, missing=listing.missing())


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
