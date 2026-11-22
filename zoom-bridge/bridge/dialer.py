"""Start a call in the Zoom app (Zoom Phone) via its `zoomphonecall://` link.

Zoom Phone wants international format, so a Japanese local number like 03-1234-5678
becomes +81312345678 (leading 0 dropped, country code added).
"""

import re
import subprocess
from collections.abc import Callable

_DIGITS = re.compile(r"^\+?\d{3,15}$")


def to_international(number: str, country_code: str = "81") -> str:
    cleaned = re.sub(r"[\s\-().]", "", number)
    if not _DIGITS.match(cleaned):
        raise ValueError(f"Not a valid phone number: {number!r}")
    if cleaned.startswith("+"):
        return cleaned
    if cleaned.startswith("0"):
        return f"+{country_code}{cleaned[1:]}"
    return f"+{country_code}{cleaned}"


def zoom_link(number: str, country_code: str = "81") -> str:
    return f"zoomphonecall://{to_international(number, country_code)}"


def dial(number: str, country_code: str = "81", run: Callable[..., object] = subprocess.run) -> str:
    """Ask the Zoom app to call `number`. Returns the link that was opened."""
    link = zoom_link(number, country_code)
    run(["open", link], check=True)
    return link
