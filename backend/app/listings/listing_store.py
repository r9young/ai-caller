"""Save and load listings as JSON files: <listings_dir>/<code>.json."""

import re
from pathlib import Path

from app.listings.listing import Listing

_SAFE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


class ListingStore:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def _path(self, code: str) -> Path:
        if not _SAFE.match(code):
            raise ValueError(f"Invalid listing code: {code!r}")
        return self.folder / f"{code}.json"

    def save(self, listing: Listing) -> Path:
        if not listing.code:
            raise ValueError("A listing needs a code (SUUMO物件コード) before saving.")
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self._path(listing.code)
        path.write_text(listing.model_dump_json(indent=2), encoding="utf-8")
        return path

    def load(self, code: str) -> Listing | None:
        path = self._path(code)
        if not path.exists():
            return None
        return Listing.model_validate_json(path.read_text(encoding="utf-8"))

    def all(self) -> list[Listing]:
        if not self.folder.exists():
            return []
        files = sorted(self.folder.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        return [Listing.model_validate_json(p.read_text(encoding="utf-8")) for p in files]
