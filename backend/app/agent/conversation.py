"""A live voice conversation about one property: mic -> OpenAI Live -> speakers.

`VoiceConversation.run()` runs until cancelled (or the Live session closes), saves the
call to sessions/<folder>/ (see call_recording.py), and reports through `emit(message)`:

    {"type": "state", "state": "connecting" | "running", ...details}
    {"type": "transcript", "speaker": "ai" | "agent", "text": "<delta>"}
    {"type": "level", "mic": 0.0-1.0, "ai": 0.0-1.0, "mic_muted": bool}
    {"type": "info" | "error", "message": "..."}
"""

import asyncio

from openai import OpenAI

from app.agent.after_call import finish_call
from app.agent.answer_wait import CallSignals, open_call
from app.agent.call_audio import call_audio
from app.agent.call_details import call_details
from app.agent.call_end import end_after_closing
from app.agent.call_recording import CallRecording
from app.agent.call_router import CallRouter
from app.agent.conversation_loops import Emit, handle_live, send_levels, send_mic
from app.agent.instructions import build_instructions
from app.agent.live_config import live_config_from
from app.agent.live_session import LiveVoiceSession
from app.agent.mic_feed import MicFeed
from app.agent.questions import Property
from app.agent.quiet_followup import QuietFollowup
from app.agent.run_together import run_until_first_done
from app.agent.status_loop import live_status
from app.audio.device_select import select_devices
from app.audio.devices import AudioDevice
from app.booklet.booklet_store import load_booklet
from app.config import Settings


class VoiceConversation:
    def __init__(
        self,
        settings: Settings,
        emit: Emit,
        prop: Property,
        wait_for_answer: bool = False,
        router: CallRouter | None = None,
    ) -> None:
        self._wait_for_answer = wait_for_answer  # True after "Call via Zoom": open on answer
        self._router = router or CallRouter()  # operator controls (jump in / ask AI)
        self._settings = settings
        self._emit = emit
        self._prop = prop
        booklet = load_booklet(settings.booklet_path)  # static client info (answer booklet)
        self._router.client_name = booklet.client_name
        self._config = live_config_from(settings, build_instructions(prop, booklet))

    async def run(self) -> None:
        mic_dev, out_dev = select_devices(self._settings)
        recording = CallRecording(
            self._settings.sessions_dir,
            self._prop,
            call_details(self._config, self._prop, self._settings, mic_dev, out_dev),
        )
        try:
            await self._converse(recording.wrap(self._emit), recording, mic_dev, out_dev)
        finally:
            await finish_call(self._settings, recording.close(), self._emit)

    async def _converse(
        self, emit: Emit, recording: CallRecording, mic_dev: AudioDevice, out_dev: AudioDevice
    ) -> None:
        feed = MicFeed(asyncio.get_running_loop())
        ai_level = {"ai": 0.0}
        router = self._router
        await emit({"type": "state", "state": "connecting"})
        with call_audio(self._settings, mic_dev, out_dev, feed, router) as audio:
            async with LiveVoiceSession(self._config) as live:
                router.live, router.emit = live, emit
                state = {"type": "state", "state": "running", "session_id": live.session_id}
                await emit(
                    state
                    | call_details(
                        self._config, self._prop, self._settings, mic_dev, out_dev, audio
                    )
                )
                signals = CallSignals()
                await run_until_first_done(
                    send_mic(live, feed, recording.audio.write_agent, audio, router),
                    send_levels(emit, feed, ai_level, audio.gate),
                    handle_live(
                        live, audio, emit, ai_level, recording.audio.write_ai, signals, router
                    ),
                    open_call(live, signals, self._wait_for_answer),
                    end_after_closing(signals, audio.interruption),  # finishing this ends the call
                    live_status(
                        recording.transcript,
                        emit,
                        self._prop.spoken(),
                        self._settings.openai_report_model,
                        lambda: OpenAI(api_key=self._config.api_key),
                        QuietFollowup(live, signals, router, audio.speaker),
                    ),
                )
                await emit({"type": "info", "message": "The AI ended the call. Hang up in Zoom."})
