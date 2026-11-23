"""The answer booklet: static facts about the client, for answering the agent's questions.

Each item has a share level:
- share:   the AI may say `answer` when asked
- general: the AI may only say the vaguer `general` text (e.g. 安定収入あり)
- never:   kept for the operator only; never sent to the AI
"""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

Share = Literal["share", "general", "never"]


class BookletItem(BaseModel):
    topic: str  # e.g. 職業 / occupation
    answer: str  # the full answer
    share: Share = "share"
    general: str = ""  # what to say instead, for share = general

    @model_validator(mode="after")
    def _general_needs_text(self) -> "BookletItem":
        if self.share == "general" and not self.general:
            raise ValueError(f"'{self.topic}' is share: general but has no `general` text")
        return self

    def spoken(self) -> str | None:
        """What the AI may say, or None if it must not say anything."""
        return {"share": self.answer, "general": self.general}.get(self.share)


class Booklet(BaseModel):
    client_name: str = ""  # if set, the AI introduces itself as calling on their behalf
    items: list[BookletItem] = Field(default_factory=list)

    def for_ai(self) -> list[tuple[str, str]]:
        """(topic, what the AI may say), skipping `never` items."""
        return [(i.topic, s) for i in self.items if (s := i.spoken())]
