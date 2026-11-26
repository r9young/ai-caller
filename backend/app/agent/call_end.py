"""End on a spoken farewell after thanks, allowing for transcript punctuation."""

import asyncio
import re
import time

from app.agent.answer_wait import CallSignals
from app.agent.call_router import CallRouter
from app.audio.speech_interruption import SpeechInterruption

_THANKS = r"ありがとうございま(?:す|した)"
_GOODBYE = r"(?:それでは\W*)?失礼(?:いた|致)?します"
_FAREWELL = re.compile(rf"{_THANKS}\W*{_GOODBYE}\W*$")
_RECIPROCAL = re.compile(
    rf"\W*(?:はい\W*)?(?:こちらこそ\W*)?(?:(?:{_THANKS}\W*)?{_GOODBYE}|{_THANKS})\W*"
)
AFTER_CLOSING_QUIET_S = 1.5  # end once the AI has been quiet this long after closing


async def end_after_closing(
    signals: CallSignals,
    interruption: SpeechInterruption | None = None,
    router: CallRouter | None = None,
) -> None:
    """Returns (which ends the call) after the closing line has been spoken."""
    last_cut = 0.0
    fresh_ai = agent_start = seen_agent = since_takeover = 0
    while True:
        await asyncio.sleep(0.2)
        if router and router.takeover:
            # A closing cut short by Jump In cannot end the operator's conversation.
            since_takeover = len(signals.ai_said)
            continue
        last_voice = signals.last_ai_voice
        if interruption:
            last_voice = max(last_voice, interruption.last_speech, signals.last_agent_text)
            if interruption.last_cut != last_cut:
                last_cut = interruption.last_cut
                agent_start, fresh_ai = seen_agent, len(signals.ai_said)
            if interruption.yielding:
                fresh_ai = len(signals.ai_said)  # generated closing audio was cut
        seen_agent = len(signals.heard)
        if time.monotonic() - last_voice <= AFTER_CLOSING_QUIET_S:
            continue
        closed = _FAREWELL.search(signals.ai_said, max(since_takeover, len(signals.ai_said) - 100))
        if closed and (
            (closed.start() >= fresh_ai and signals.last_ai_voice >= last_cut)
            or _RECIPROCAL.fullmatch(signals.heard[agent_start:])
        ):
            return
