"""End the call automatically once the AI has said its closing line and finished speaking.

The closing line is CLOSING (「…ご対応いただき、ありがとうございました。失礼いたします。」);
its middle part never appears in the opening, so it is a safe signal.
"""

import asyncio
import time

from app.agent.answer_wait import CallSignals

CLOSING_MARK = "ご対応いただき"
AFTER_CLOSING_QUIET_S = 1.5  # end once the AI has been quiet this long after closing


async def end_after_closing(signals: CallSignals) -> None:
    """Returns (which ends the call) after the closing line has been spoken."""
    while True:
        await asyncio.sleep(0.2)
        closed = CLOSING_MARK in signals.ai_said
        quiet = time.monotonic() - signals.last_ai_voice > AFTER_CLOSING_QUIET_S
        if closed and quiet:
            return
