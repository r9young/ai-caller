"""A rental listing: the per-call (variable) information about one property.

Read from a SUUMO page (or typed in), checked by the operator, then saved and used for
the call: the agency phone number to dial, and the property details the AI talks about.
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Agency(BaseModel):
    name: str = ""
    phone: str = ""  # the number Zoom dials, e.g. 03-6435-0195
    address: str = ""
    hours: str = ""


class PageNote(BaseModel):
    topic: Literal["費用", "入居条件", "設備", "契約", "周辺環境"]
    source: str  # section or table label on this listing
    quote: str


class Listing(BaseModel):
    source: str = "suumo"
    url: str = ""
    code: str = Field(default="", description="SUUMO物件コード; also the saved file name")
    name: str = ""  # building name
    room: str = ""  # e.g. 204
    floor: str = ""  # e.g. 2階/7階建
    layout: str = ""  # 間取り, e.g. 1DK
    size_m2: float | None = None
    rent_yen: int | None = None
    management_fee_yen: int | None = None
    address: str = ""
    stations: list[str] = Field(default_factory=list)
    building_type: str = ""
    built: str = ""  # 築年数, e.g. 築3年
    costs: dict[str, str] = Field(default_factory=dict)
    unit_details: dict[str, str] = Field(default_factory=dict)
    terms: dict[str, str] = Field(default_factory=dict)
    amenities: list[str] = Field(default_factory=list)
    highlights: list[str] = Field(default_factory=list)
    page_notes: list[PageNote] = Field(default_factory=list)
    agency: Agency = Field(default_factory=Agency)
    updated_on: str = ""  # 情報更新日 on SUUMO
    fetched_at: datetime | None = None

    def missing(self) -> list[str]:
        """Fields the call needs that are still empty (operator must fill them in)."""
        needed = {"name": self.name, "agency phone": self.agency.phone}  # room: optional (1棟)
        return [label for label, value in needed.items() if not value]
