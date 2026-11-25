"""Deliver a specific next step selected by the existing provisional call review."""

import time
from dataclasses import dataclass

from app.agent.answer_wait import CallSignals
from app.agent.call_router import CallRouter
from app.agent.live_session import LiveVoiceSession
from app.audio.speaker_output import SpeakerOutput
from app.extraction.status_preview import QuietAction

QUIET_S = 8.0
_CUES = {
    "offer_profile": (
        "Use at most two short Japanese sentences. Introduce one brief, previously unmentioned "
        "shareable tenant fact from the booklet. Then ask 「収入や今後の予定をまとめた資料を"
        "メールでお送りしてもよろしいでしょうか。」 and wait."
    ),
    "ask_email": "The agent agreed to email. Ask for their destination email address and listen.",
    "arrange_line": (
        "The agent chose LINE. Ask them to send the add-friend link by SMS to the client's "
        "booklet mobile, giving the number if needed. Wait for their reply."
    ),
    "ask_alternative": (
        "Ask which other method the agent prefers for receiving the profile. If they offered "
        "only a callback, ask for their telephone number. Wait for their reply."
    ),
}


@dataclass
class QuietFollowup:
    live: LiveVoiceSession
    signals: CallSignals
    router: CallRouter
    speaker: SpeakerOutput

    def ready(self) -> bool:
        last_activity = max(
            self.signals.last_agent_text, self.signals.last_ai_voice, self.router.last_agent_voice
        )
        return (
            self.router.ai_to_call
            and time.monotonic() - last_activity >= QUIET_S
            and not self.speaker.is_active(tail_ms=int(QUIET_S * 1000))
        )

    async def say(self, action: QuietAction) -> None:
        await self.live.say(
            "Only if the line is still quiet and this step is still open: "
            + _CUES[action]
            + " Yield immediately if the agent speaks."
        )
