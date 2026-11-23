"""The switchboard for operator controls: who hears what, in each mode.

    mode        AI voice ->        operator mic ->     agent voice ->
    ai          call + headset     (nowhere)           AI + headset
    takeover    headset only       call + AI           AI + headset
    asking      headset only       AI only (private)   AI + headset

"asking" is only possible during takeover (so a private answer can never reach the call).
Mode changes are also told to the AI, so it knows when to stay silent or continue.
"""

import time

from app.agent.live_session import LiveVoiceSession
from app.agent.operator_messages import ask_message, hand_back_cue, takeover_message

VOICE_LEVEL = 0.01  # above this a chunk counts as someone speaking


class CallRouter:
    def __init__(self, client_name: str = "") -> None:
        self.client_name = client_name
        self.enabled = False  # True once operator mic + headset are running
        self.takeover = False
        self.asking = False
        self.paused = False  # AI holds back (operator_actions.set_paused)
        self.instructions: list[str] = []  # typed private instructions sent this call
        self.live: LiveVoiceSession | None = None
        self.clear_call_output = lambda: None  # set by the call: drops queued AI audio
        self.emit = None  # set by the call: tells the page + transcript about mode changes
        self.last_operator_voice = 0.0
        self.last_agent_voice = 0.0

    # --- routing decisions (used by the audio loops) ---
    @property
    def ai_to_call(self) -> bool:
        return not (self.takeover or self.paused)

    @property
    def ai_private(self) -> bool:
        """The AI's words don't reach the agent right now (jumped in or paused)."""
        return not self.ai_to_call

    @property
    def operator_to_call(self) -> bool:
        return self.takeover and not self.asking

    @property
    def operator_to_ai(self) -> bool:
        return self.takeover

    def input_speaker(self) -> str:
        """Who most likely said the words Live just transcribed."""
        if self.asking:
            return "operator"
        if self.takeover and self.last_operator_voice > self.last_agent_voice:
            return "operator"
        return "agent"

    def heard(self, who: str, level: float) -> None:
        if level > VOICE_LEVEL:
            setattr(self, f"last_{who}_voice", time.monotonic())

    # --- controls (from the test page) ---
    async def set_takeover(self, on: bool) -> None:
        if not self.enabled or on == self.takeover:
            return
        self.takeover, self.asking = on, False
        if on:
            self.clear_call_output()  # cut the AI off mid-sentence
            await self._tell(takeover_message(self.client_name))
            await self._announce("Operator jumped in; the AI is listening.")
        else:
            await self._announce("Handed back to the AI.")
            if self.live:
                await self.live.say(hand_back_cue())

    async def set_asking(self, on: bool) -> None:
        if not (self.enabled and self.takeover) or on == self.asking:
            return
        self.asking = on
        if on:
            await self._tell(ask_message(self.client_name))
        await self._announce("Private question to the AI…" if on else "Back to the call.")

    def mode(self) -> dict:
        return {"takeover": self.takeover, "asking": self.asking, "paused": self.paused}

    async def _announce(self, note: str) -> None:
        if self.emit:
            await self.emit({"type": "mode", **self.mode()})
            await self.emit({"type": "info", "message": note})

    async def _tell(self, text: str) -> None:
        if self.live:
            await self.live.add_instructions(text)
