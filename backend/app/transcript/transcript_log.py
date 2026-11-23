"""Timestamped transcript of a call: turns by ai / agent (/ operator later).

Live sends text in small pieces (deltas). A piece joins its speaker's current turn while
that speaker's text keeps flowing (gap < JOIN_GAP_S), even if the other side's text came
in between: the agent's speech-to-text arrives late, overlapping the start of the AI's
reply. Saved as transcript.jsonl (one turn per line) and transcript.txt.
"""

import json
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

JOIN_GAP_S = 1.5  # max pause between pieces of one turn
LABELS = {
    "ai": "AI",
    "ai_private": "AI (private, to the operator)",
    "agent": "Agent",
    "operator": "Operator",
    "system": "System",
}


@dataclass
class Turn:
    speaker: str
    text: str
    start_s: float  # seconds since the call started
    at: str  # wall-clock time (ISO)


class TranscriptLog:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._t0 = clock()
        self._turns: list[Turn] = []
        self._open: dict[str, Turn] = {}  # each speaker's turn that is still receiving text
        self._last: dict[str, float] = {}  # when each speaker's last piece arrived

    def add(self, speaker: str, text: str) -> None:
        now = self._clock()
        open_turn = self._open.get(speaker)
        if speaker != "system" and open_turn and now - self._last.get(speaker, -1e9) < JOIN_GAP_S:
            open_turn.text += text
        elif speaker != "system" and self._turns and self._turns[-1].speaker == speaker:
            self._turns[-1].text += text  # same speaker still talking after a longer pause
            self._open[speaker] = self._turns[-1]
        else:
            start = round(now - self._t0, 2)
            turn = Turn(speaker, text, start, datetime.now().astimezone().isoformat())
            self._turns.append(turn)
            self._open[speaker] = turn
        self._last[speaker] = now

    @property
    def turns(self) -> list[Turn]:
        return [Turn(t.speaker, t.text.strip(), t.start_s, t.at) for t in self._turns]

    def write(self, folder: Path) -> None:
        turns = self.turns
        with (folder / "transcript.jsonl").open("w", encoding="utf-8") as f:
            for turn in turns:
                f.write(json.dumps(asdict(turn), ensure_ascii=False) + "\n")
        lines = [
            f"[{_mmss(t.start_s)}] {LABELS.get(t.speaker, t.speaker)}: {t.text}" for t in turns
        ]
        (folder / "transcript.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _mmss(seconds: float) -> str:
    return f"{int(seconds // 60):02d}:{int(seconds % 60):02d}"
