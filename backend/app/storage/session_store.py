"""One folder per call, e.g. sessions/2026-11-23_1430_パークアクシス新宿百人町-204/."""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any


def slug(label: str, limit: int = 40) -> str:
    """Safe folder-name part: keeps letters/digits (incl. Japanese), turns the rest into '-'."""
    cleaned = re.sub(r"[^\w]+", "-", label, flags=re.UNICODE).strip("-_")
    return cleaned[:limit] or "call"


def new_session_dir(root: Path, label: str, now: datetime | None = None) -> Path:
    """Create and return a fresh, unique folder for one call."""
    now = now or datetime.now()
    base = f"{now:%Y-%m-%d_%H%M}_{slug(label)}"
    folder, n = root / base, 2
    while folder.exists():
        folder, n = root / f"{base}-{n}", n + 1
    folder.mkdir(parents=True)
    return folder


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
