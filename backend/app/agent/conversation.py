"""A live voice conversation about one property: mic -> OpenAI Live -> speakers.

`VoiceConversation.run()` runs until cancelled (or the Live session closes) and reports
what happens through `emit(message)`, each a JSON-ready dict:

    {"type": "state", "state": "connecting" | "running", ...details}
    {"type": "transcript", "speaker": "ai" | "agent", "text": "<delta>"}
    {"type": "level", "mic": 0.0-1.0, "ai": 0.0-1.0, "mic_muted": bool}
    {"type": "info" | "error", "message": "..."}
"""

import asyncio

from app.agent.conversation_loops import Emit, handle_live, send_levels, send_mic
from app.agent.instructions import build_instructions, build_opening
from app.agent.live_config import LiveConfig, live_config_from
from app.agent.live_session import LiveVoiceSession
from app.agent.mic_feed import MicFeed
from app.agent.questions import Property
from app.audio.device_select import select_devices
from app.audio.devices import AudioDevice
from app.audio.echo_mode import mic_gate
from app.audio.mic_input import MicInput
from app.audio.speaker_output import SpeakerOutput
from app.booklet.booklet_store import load_booklet
from app.config import Settings


class VoiceConversation:
    def __init__(self, settings: Settings, emit: Emit, prop: Property) -> None:
        self._settings = settings
        self._emit = emit
        self._prop = prop
        booklet = load_booklet(settings.booklet_path)  # static client info (answer booklet)
        self._opening = build_opening(prop, booklet)
        self._config = live_config_from(settings, build_instructions(prop, booklet))

    def _running_state(self, live: LiveVoiceSession, mic: AudioDevice, out: AudioDevice) -> dict:
        c: LiveConfig = self._config
        return {
            "type": "state",
            "state": "running",
            "property": self._prop.spoken(),
            "session_id": live.session_id,
            "model": c.model,
            "voice": c.voice,
            "delegate_model": c.delegate_model,
            "web_search": bool(c.delegate_model and c.delegate_web_search),
            "input_device": mic.name,
            "output_device": out.name,
            "echo_mode": self._settings.audio_echo_mode,
        }

    async def run(self) -> None:
        s = self._settings
        mic_dev, out_dev = select_devices(s)
        feed = MicFeed(asyncio.get_running_loop())
        ai_level = {"ai": 0.0}
        await self._emit({"type": "state", "state": "connecting"})
        with SpeakerOutput(out_dev) as speaker:
            gate = mic_gate(s.audio_echo_mode, speaker, s.audio_echo_tail_ms)
            with MicInput(mic_dev, feed.on_mic, mute_when=gate):
                async with LiveVoiceSession(self._config) as live:
                    await self._emit(self._running_state(live, mic_dev, out_dev))
                    await live.say(
                        f"Open the call by saying exactly this, then wait: {self._opening}"
                    )
                    await run_until_first_done(
                        send_mic(live, feed),
                        send_levels(self._emit, feed, ai_level, gate),
                        handle_live(live, speaker, self._emit, ai_level),
                    )


async def run_until_first_done(*coros) -> None:
    """Run the loops together; when one ends (or fails), stop the others."""
    tasks = [asyncio.create_task(c) for c in coros]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()  # re-raise if a loop failed
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
