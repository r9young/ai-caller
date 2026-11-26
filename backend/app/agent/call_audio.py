"""Opens all audio for one call: call output, agent input, and (if set up) the operator's
mic and headset. Everything that comes from the agent also goes to the operator's headset."""

import asyncio
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass

from app.agent.call_router import CallRouter
from app.agent.mic_feed import MicFeed
from app.agent.operator_audio import OperatorAudio, operator_configured
from app.audio.devices import AudioDevice
from app.audio.echo_mode import mic_gate
from app.audio.mic_input import MicInput
from app.audio.pcm import level
from app.audio.speaker_output import SpeakerOutput
from app.audio.speech_interruption import SpeechInterruption
from app.config import Settings


@dataclass
class CallAudio:
    speaker: SpeakerOutput  # into the call (Zoom mic)
    gate: object  # half-duplex mic gate (or None)
    operator: OperatorAudio | None  # None when operator controls aren't set up
    interruption: SpeechInterruption | None = None


@contextmanager
def call_audio(
    settings: Settings,
    mic_dev: AudioDevice,
    out_dev: AudioDevice,
    feed: MicFeed,
    router: CallRouter,
) -> Iterator[CallAudio]:
    with SpeakerOutput(out_dev) as speaker, ExitStack() as stack:
        gate = mic_gate(settings.audio_echo_mode, speaker, settings.audio_echo_tail_ms)
        operator = None
        if operator_configured(settings):
            operator = stack.enter_context(OperatorAudio(settings, speaker, router))

        def clear_ai_playback() -> None:
            speaker.clear()
            if operator:
                operator.headset.clear("ai")

        router.clear_ai_playback = clear_ai_playback
        router.enabled = operator is not None and operator.can_talk
        interruption = SpeechInterruption() if gate is None else None
        loop = asyncio.get_running_loop()

        def check_interruption(pcm: bytes, was_playing: bool) -> None:
            if interruption.hear(pcm, was_playing and router.ai_to_call):
                clear_ai_playback()
            router.last_agent_voice = interruption.last_speech

        def on_agent(pcm: bytes) -> None:  # audio thread
            feed.on_mic(pcm)
            if interruption:
                # Capture overlap at the mic, even if the event loop is busy.
                playing = router.ai_to_call and speaker.is_active(tail_ms=40)
                loop.call_soon_threadsafe(check_interruption, pcm, playing)
            else:
                router.heard("agent", level(pcm))
            if operator:
                operator.headset.write("agent", pcm)  # operator listens in

        stack.enter_context(MicInput(mic_dev, on_agent, mute_when=gate))
        yield CallAudio(speaker, gate, operator, interruption)
