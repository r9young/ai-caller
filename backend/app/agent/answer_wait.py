"""Opening the call at the right moment.

Manual start: open right away. After "Call via Zoom": the AI is already listening while
it rings; it opens once the agent has answered and finished their greeting
(「はい、〇〇不動産です」), i.e. their speech-to-text has gone quiet for a moment.
"""

import asyncio
import time

from app.agent.call_router import CallRouter
from app.agent.live_session import LiveVoiceSession
from app.agent.network_messages import is_network_message
from app.agent.opening import opening_line

RING_TIMEOUT_S = 60  # give up if nobody answers
GREETING_QUIET_S = 1.0  # agent finished their greeting when their text stops this long


class NoAnswer(RuntimeError):
    pass


class NotReachable(RuntimeError):
    """The line played a network announcement or voicemail instead of a person."""


class CallSignals:
    """Filled in by handle_live as the call goes on."""

    def __init__(self) -> None:
        self.agent_spoke = asyncio.Event()
        self.last_agent_text = 0.0
        self.heard = ""  # what the other side said before the AI opened
        self.ai_said = ""  # everything the AI said (to notice its closing line)
        self.last_ai_voice = time.monotonic()

    def ai_text(self, text: str) -> None:
        self.ai_said += text

    def ai_voice(self) -> None:
        self.last_ai_voice = time.monotonic()

    def agent_text(self, text: str = "") -> None:
        self.last_agent_text = time.monotonic()
        self.heard += text
        self.agent_spoke.set()


async def open_call(
    live: LiveVoiceSession, signals: CallSignals, wait_for_answer: bool, router: CallRouter
) -> None:
    if wait_for_answer:
        try:
            await asyncio.wait_for(signals.agent_spoke.wait(), RING_TIMEOUT_S)
        except TimeoutError as e:
            raise NoAnswer(f"No answer after {RING_TIMEOUT_S} s.") from e
        while time.monotonic() - signals.last_agent_text < GREETING_QUIET_S:
            await asyncio.sleep(0.1)
        if is_network_message(signals.heard):
            raise NotReachable(f"Not reachable (recorded message): 「{signals.heard.strip()}」")
    if router.ai_to_call:
        opening = opening_line(router.client_name)
        await live.say(f"Say only this, then stop and wait for the agent's reply: {opening}")
    await asyncio.Event().wait()  # stay running; the call ends through the other loops
