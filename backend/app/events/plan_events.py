"""Translate internal call messages into the plan's WebSocket events (plan.md section 2):

state_changed, transcript_turn, ai_speaking/ai_stopped, agent_speaking/agent_stopped,
operator_instruction_used, status_updated, report_ready, error.
One PlanEvents per connection (it remembers who is speaking, to send start/stop events).
"""

from datetime import datetime
from typing import Any

SPEAKING = 0.01  # level above which someone counts as speaking


class PlanEvents:
    def __init__(self) -> None:
        self._speaking = {"ai": False, "agent": False}

    def map(self, msg: dict[str, Any]) -> list[dict[str, Any]]:
        kind = msg.get("type")
        if kind == "state":
            return [{"event": "state_changed", "state": msg["state"]}]
        if kind == "transcript":
            text = msg["text"]
            if msg["speaker"] == "operator" and text.startswith("[instruction] "):
                return [
                    {
                        "event": "operator_instruction_used",
                        "text": text.removeprefix("[instruction] "),
                    }
                ]
            return [
                {
                    "event": "transcript_turn",
                    "speaker": msg["speaker"],
                    "text": text,
                    "timestamp": datetime.now().astimezone().isoformat(),
                }
            ]
        if kind == "level":
            return self._speaking_changes({"ai": msg["ai"], "agent": msg["mic"]})
        if kind == "status":
            return [{"event": "status_updated", "status": msg["status"]}]
        if kind == "report":
            return [{"event": "report_ready", "session_id": msg["folder"]}]
        if kind == "error":
            return [{"event": "error", "message": msg["message"]}]
        return []

    def _speaking_changes(self, levels: dict[str, float]) -> list[dict[str, Any]]:
        out = []
        for who, value in levels.items():
            now = value > SPEAKING
            if now != self._speaking[who]:
                self._speaking[who] = now
                out.append({"event": f"{who}_speaking" if now else f"{who}_stopped"})
        return out
