"""Phone numbers for Zoom Phone: international format (+81...), Japanese local by default."""

import re

_DIGITS = re.compile(r"^\+?\d{3,15}$")
# Free-call / carrier-prefix numbers that internet phones like Zoom usually cannot reach.
UNREACHABLE_PREFIXES = ("00", "0120", "0800", "0570")


class BadNumber(ValueError):
    pass


def to_international(number: str, country_code: str = "81") -> str:
    """'090-1234-5678' -> '+819012345678'; '+61 4..' stays as is."""
    cleaned = re.sub(r"[\s\-().]", "", number)
    if not _DIGITS.match(cleaned):
        raise BadNumber(f"Not a valid phone number: {number!r}")
    if cleaned.startswith(UNREACHABLE_PREFIXES):
        raise BadNumber(
            f"{number} is a free-call/tracking number (e.g. HOME'S 0037-...). "
            "Zoom can't call it; use the agency's direct number."
        )
    if cleaned.startswith("+"):
        return cleaned
    return f"+{country_code}{cleaned.removeprefix('0')}"
