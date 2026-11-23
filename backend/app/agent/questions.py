"""The questions the AI asks on every call (plan.md section 5).

Each question maps to one field in the JSON report (step 8), so the list here is the
single source of truth for both the conversation and the extraction.
"""

from dataclasses import dataclass

from app.listings.listing import Listing


@dataclass(frozen=True)
class Question:
    key: str  # report field name
    ja: str  # how the AI asks it
    en: str  # meaning, for the operator and the extractor


QUESTIONS: tuple[Question, ...] = (
    Question(
        key="availability",
        ja="こちらの物件は、まだ募集中でしょうか。",
        en="Is the property still available?",
    ),
    Question(
        key="applications",
        ja="すでに申込みは入っていますか。",
        en="Are there any applications?",
    ),
    Question(
        key="foreign_applicants",
        ja="外国籍でも申込みは可能でしょうか。",
        en="Are foreign applicants accepted?",
    ),
)


@dataclass(frozen=True)
class Property:
    name: str  # e.g. シティハウス東京新橋
    room: str = ""  # e.g. 712 or 712号室
    listing: Listing | None = None  # full details (from SUUMO), if known

    @classmethod
    def from_listing(cls, listing: Listing) -> "Property":
        return cls(name=listing.name, room=listing.room, listing=listing)

    def spoken(self) -> str:
        """How the AI names the property: 'シティハウス東京新橋の712号室'."""
        room = self.room.strip()
        if not room:
            return self.name.strip()
        if not room.endswith("号室"):
            room += "号室"
        return f"{self.name.strip()}の{room}"
