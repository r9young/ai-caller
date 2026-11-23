"""Ask the Zoom desktop app (Zoom Phone) to dial a number, via its zoomphonecall:// link."""

import subprocess
from collections.abc import Callable

from app.calling.phone_number import to_international


def zoom_link(number: str) -> str:
    return f"zoomphonecall://{to_international(number)}"


def dial(number: str, run: Callable[..., object] | None = None) -> str:
    """Opens the link (macOS `open`); Zoom places the call. Returns the link."""
    link = zoom_link(number)
    (run or subprocess.run)(["open", link], check=True)  # looked up at call time (testable)
    return link
