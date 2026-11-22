"""Zoom bridge: connect Zoom Phone calls to the AI backend.

    uv run python cli.py zoom-settings      the Zoom settings to set once
    uv run python cli.py check              cables, Zoom app, listen-in device
    uv run python cli.py backend            terminal 1: AI backend wired to the cables
    uv run python cli.py call 03-1234-5678  terminal 2: dial in Zoom, listen in

Each command lives in its own file under commands/.
"""

import argparse

from commands import backend, call, check, monitor, zoom_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Connect Zoom Phone calls to the AI backend")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in (zoom_settings, check, backend, call, monitor):
        command.register(sub)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
