"""Terminal test harness for the backend (no frontend needed).

    uv run python cli.py devices              # list audio devices, show which ones .env selects
    uv run python cli.py echo [--mode live]   # audio round-trip test
    uv run python cli.py say                  # AI speaks one Japanese sentence
    uv run python cli.py talk --property シティハウス東京新橋 --room 712
                                              # full three-question call; you play the agent
    uv run python cli.py report [folder]      # write the report for a saved call (default: newest)

Each command lives in its own file under commands/.
"""

import argparse

from commands import devices, echo, report, say, talk


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AI Caller backend test harness")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in (devices, echo, say, talk, report):
        command.register(sub)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
