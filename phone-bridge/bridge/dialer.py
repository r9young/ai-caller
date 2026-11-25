"""Start a phone call through the iPhone, using FaceTime on the Mac.

`open tel:<number>` hands the number to FaceTime, which places the call through the
paired iPhone ("Calls from iPhone"). macOS usually asks for a one-click confirmation.
"""

import re
import subprocess
from collections.abc import Callable

_ALLOWED = re.compile(r"^\+?\d{3,15}$")


def normalize(number: str) -> str:
    """Strip spaces, hyphens, dots and brackets: '03-1234-5678' -> '0312345678'."""
    cleaned = re.sub(r"[\s\-().]", "", number)
    if not _ALLOWED.match(cleaned):
        raise ValueError(f"Not a valid phone number: {number!r}")
    return cleaned


def dial(number: str, run: Callable[..., object] = subprocess.run) -> str:
    """Ask FaceTime to call `number`. Returns the normalized number."""
    cleaned = normalize(number)
    run(["open", f"tel:{cleaned}"], check=True)
    return cleaned
