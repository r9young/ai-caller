"""A live voice conversation about one property: mic -> OpenAI Live -> speakers.

`VoiceConversation.run()` runs until cancelled (or the Live session closes), saves the
call to sessions/<folder>/ (see call_recording.py), and reports through `emit(message)`:

    {"type": "state", "state": "connecting" | "running", ...details}
    {"type": "transcript", "speaker": "ai" | "agent", "text": "<delta>"}
    {"type": "level", "mic": 0.0-1.0, "ai": 0.0-1.0, "mic_muted": bool}
    {"type": "info" | "error", "message": "..."}
"""

import asyncio

from app.agent.after_call import report_after_call
from app.agent.answer_wait import CallSignals, open_call
from app.agent.call_end import end_after_closing
from app.agent.call_recording import CallRecording
from app.agent.conversation_loops import Emit, handle_live, send_levels, send_mic
from app.agent.instructions import build_instructions, build_opening
from app.agent.live_config import live_config_from
from app.agent.live_session import LiveVoiceSession
from app.agent.mic_feed import MicFeed
from app.agent.questions import Property
from app.agent.run_together import run_until_first_done
from app.audio.device_select import select_devices
from app.audio.devices import AudioDevice
from app.audio.echo_mode import mic_gate
from app.audio.mic_input import MicInput
from app.audio.speaker_output import SpeakerOutput
from app.booklet.booklet_store import load_booklet
from app.config import Settings

_REPORT_TASKS: set[asyncio.Task] = set()  # keep running report tasks referenced


class VoiceConversation:
    def __init__(
        self, settings: Settings, emit: Emit, prop: Property, wait_for_answer: bool = False
    ) -> None:
        self._wait_for_answer = wait_for_answer  # True after "Call via Zoom": open on answer
        self._settings = settings
        self._emit = emit
        self._prop = prop
        booklet = load_booklet(settings.booklet_path)  # static client info (answer booklet)
        self._opening = build_opening(prop, booklet)
        self._config = live_config_from(settings, build_instructions(prop, booklet))

    def _details(self, mic: AudioDevice, out: AudioDevice) -> dict:
        c = self._config
        return {
            "property": self._prop.spoken(),
            "model": c.model,
            "voice": c.voice,
            "delegate_model": c.delegate_model,
            "web_search": bool(c.delegate_model and c.delegate_web_search),
            "input_device": mic.name,
            "output_device": out.name,
            "echo_mode": self._settings.audio_echo_mode,
        }

    async def run(self) -> None:
        mic_dev, out_dev = select_devices(self._settings)
        recording = CallRecording(
            self._settings.sessions_dir, self._prop, self._details(mic_dev, out_dev)
        )
        try:
            await self._converse(recording.wrap(self._emit), recording, mic_dev, out_dev)
        finally:
            folder = recording.close()
            await self._emit({"type": "info", "message": f"Call saved: sessions/{folder.name}"})
            # In the background, so Stop returns at once; the report arrives later.
            task = asyncio.create_task(report_after_call(self._settings, folder, self._emit))
            _REPORT_TASKS.add(task)
            task.add_done_callback(_REPORT_TASKS.discard)

    async def _converse(
        self, emit: Emit, recording: CallRecording, mic_dev: AudioDevice, out_dev: AudioDevice
    ) -> None:
        s = self._settings
        feed = MicFeed(asyncio.get_running_loop())
        ai_level = {"ai": 0.0}
        await emit({"type": "state", "state": "connecting"})
        with SpeakerOutput(out_dev) as speaker:
            gate = mic_gate(s.audio_echo_mode, speaker, s.audio_echo_tail_ms)
            with MicInput(mic_dev, feed.on_mic, mute_when=gate):
                async with LiveVoiceSession(self._config) as live:
                    state = {"type": "state", "state": "running", "session_id": live.session_id}
                    await emit(state | self._details(mic_dev, out_dev))
                    signals = CallSignals()
                    await run_until_first_done(
                        send_mic(live, feed, recording.audio.write_agent),
                        send_levels(emit, feed, ai_level, gate),
                        handle_live(
                            live, speaker, emit, ai_level, recording.audio.write_ai, signals
                        ),
                        open_call(live, self._opening, signals, self._wait_for_answer),
                        end_after_closing(signals),  # finishing this ends the call
                    )
                    await emit(
                        {"type": "info", "message": "The AI ended the call. Hang up in Zoom."}
                    )
