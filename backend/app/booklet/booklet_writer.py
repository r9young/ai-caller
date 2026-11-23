"""Add an answer to the booklet file, keeping its comments and layout (appends a YAML item)."""

import json
from pathlib import Path

from app.booklet.booklet import Booklet, BookletItem
from app.booklet.booklet_store import load_booklet


def _quoted(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)  # a JSON string is valid YAML, always safe


def add_item(path: Path, topic: str, answer: str) -> Booklet:
    """Append {topic, answer} (share: share) and return the reloaded booklet."""
    BookletItem(topic=topic, answer=answer)  # validate first
    before = path.read_text(encoding="utf-8") if path.exists() else "items:\n"
    if "items:" not in before:
        before = before.rstrip("\n") + "\nitems:\n"
    block = f"  - topic: {_quoted(topic)}\n    answer: {_quoted(answer)}\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(before.rstrip("\n") + "\n" + block, encoding="utf-8")
    try:
        return load_booklet(path)
    except Exception:
        path.write_text(before, encoding="utf-8")  # never leave a broken booklet behind
        raise
