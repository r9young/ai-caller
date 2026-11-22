"""Prints conversation events in the terminal, one line per speaker turn."""

from typing import Any

LABELS = {"ai": "AI   ", "agent": "Agent"}


class TranscriptPrinter:
    def __init__(self) -> None:
        self._speaker: str | None = None

    async def __call__(self, message: dict[str, Any]) -> None:
        kind = message.get("type")
        if kind == "transcript":
            speaker = message["speaker"]
            if speaker != self._speaker:
                print(f"\n{LABELS.get(speaker, speaker)}: ", end="")
                self._speaker = speaker
            print(message["text"], end="", flush=True)
        elif kind == "state":
            self._newline()
            print(f"[{message['state']}] {message.get('property', '')}".rstrip())
        elif kind in ("info", "error"):
            self._newline()
            print(f"[{kind}] {message['message']}")

    def _newline(self) -> None:
        if self._speaker is not None:
            print()
            self._speaker = None
