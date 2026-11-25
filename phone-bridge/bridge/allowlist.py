"""Guard against dialing the wrong number.

Only numbers listed in `allowed_numbers.txt` can be called, and every call needs the
last four digits typed back before it is placed. This stops a typo, or an example
number copied from the docs, from ringing a stranger's phone.
"""

from pathlib import Path

from bridge.dialer import normalize

ALLOWLIST_FILE = Path(__file__).resolve().parent.parent / "allowed_numbers.txt"


def canonical(number: str) -> str:
    """Normalize and treat +81 and a leading 0 as the same: '+81 3-...' -> '03...'."""
    cleaned = normalize(number)
    return "0" + cleaned[3:] if cleaned.startswith("+81") else cleaned


def load(path: Path = ALLOWLIST_FILE) -> set[str]:
    """Read the allowlist: one number per line, '#' starts a comment. Missing file = empty."""
    if not path.exists():
        return set()
    numbers: set[str] = set()
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        entry = line.split("#", 1)[0].strip()
        if not entry:
            continue
        try:
            numbers.add(canonical(entry))
        except ValueError as e:
            raise ValueError(f"{path.name} line {line_no}: {e}") from None
    return numbers


def blocked_reason(number: str, allowed: set[str], force: bool = False) -> str | None:
    """None if `number` may be dialed, otherwise a message saying why not."""
    if force or canonical(number) in allowed:
        return None
    return (
        f"{number} is not in {ALLOWLIST_FILE.name}. Add it there if you really mean to call it,"
        " or pass --force for a one-off call."
    )


def confirmed(number: str, typed: str) -> bool:
    """True only if the user typed the last four digits of the number being dialed."""
    return typed.strip() == canonical(number)[-4:]
