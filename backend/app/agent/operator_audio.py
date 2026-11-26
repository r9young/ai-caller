"""The operator's own audio: their mic (to jump into the call / ask the AI) and their
headset (to hear the agent and the AI). Enabled when OPERATOR_INPUT_DEVICE and
OPERATOR_OUTPUT_DEVICE are set (zoom-bridge `backend` sets them)."""

import threading
from collections import deque

from app.agent.call_router import CallRouter
from app.audio.device_select import resolve_device
from app.audio.echo_mode import looks_like_speakers
from app.audio.mic_input import MicInput
from app.audio.mixed_output import MixedOutput
from app.audio.monitor_level import AgentMonitorLevel
from app.audio.pcm import level
from app.audio.speaker_output import SpeakerOutput
from app.config import Settings


def operator_configured(settings: Settings) -> bool:
    return bool(settings.operator_input_device and settings.operator_output_device)


class OperatorAudio:
    def __init__(self, settings: Settings, call_speaker: SpeakerOutput, router: CallRouter) -> None:
        self._router = router
        self._call = call_speaker
        self._chunks: deque[bytes] = deque(maxlen=25)  # ~0.5 s of operator mic for the AI
        self._lock = threading.Lock()
        self._agent_level = AgentMonitorLevel()
        mic = resolve_device(settings.operator_input_device, "input")
        self.headset = MixedOutput(
            resolve_device(settings.operator_output_device, "output"), ("agent", "ai")
        )
        self._mic = MicInput(mic, self._on_mic)
        self.mic_name, self.headset_name = mic.name, self.headset.device.name
        # On loudspeakers the operator mic would pick up the agent and echo it into the call,
        # so talking (jump in / ask) needs headphones; listening in works either way.
        self.can_talk = not looks_like_speakers(self.headset.device)

    def monitor_agent(self, pcm: bytes) -> None:
        self.headset.write("agent", self._agent_level.apply(pcm))

    def _on_mic(self, pcm: bytes) -> None:  # audio thread
        self._router.heard("operator", level(pcm))
        if self._router.operator_to_ai:
            with self._lock:
                self._chunks.append(pcm)
        if self._router.operator_to_call:
            self._call.write(pcm)  # the agent hears the operator

    def pop(self) -> bytes | None:
        """Next chunk of operator speech for the AI (None if nothing waiting)."""
        with self._lock:
            return self._chunks.popleft() if self._chunks else None

    def __enter__(self) -> "OperatorAudio":
        self.headset.__enter__()
        self._mic.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._mic.stop()
        self.headset.__exit__(*exc)
