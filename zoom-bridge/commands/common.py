"""Small helpers shared by the commands."""

import contextlib
import sys


def fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def wait_for_enter() -> None:
    with contextlib.suppress(KeyboardInterrupt, EOFError):
        input()
