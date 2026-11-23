"""Opening the call at the right moment.

Manual start: open right away. After "Call via Zoom": the AI is already listening while
it rings; it opens once the agent has answered and finished their greeting
(「はい、〇〇不動産です」), i.e. their speech-to-text has gone quiet for a moment.
"""

import asyncio
import time

from app.agent.live_session import LiveVoiceSession

RING_TIMEOUT_S = 60  # give up if nobody answers
GREETING_QUIET_S = 1.0  # agent finished their greeting when their text stops this long


class NoAnswer(RuntimeError):
    pass


class CallSignals:
    """Filled in by handle_live as the call goes on."""

    def __init__(self) -> None:
        self.agent_spoke = asyncio.Event()
        self.last_agent_text = 0.0

    def agent_text(self) -> None:
        self.last_agent_text = time.monotonic()
        self.agent_spoke.set()


async def open_call(
    live: LiveVoiceSession, opening: str, signals: CallSignals, wait_for_answer: bool
) -> None:
    if wait_for_answer:
        try:
            await asyncio.wait_for(signals.agent_spoke.wait(), RING_TIMEOUT_S)
        except TimeoutError as e:
            raise NoAnswer(f"No answer after {RING_TIMEOUT_S} s.") from e
        while time.monotonic() - signals.last_agent_text < GREETING_QUIET_S:
            await asyncio.sleep(0.1)
    await live.say(f"Open the call now by saying exactly this, then wait: {opening}")
    await asyncio.Event().wait()  # stay running; the call ends through the other loops
