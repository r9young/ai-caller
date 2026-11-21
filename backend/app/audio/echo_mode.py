"""How to keep the AI from hearing its own voice through the microphone.

- full_duplex: mic is always live. Use with headphones; the agent can interrupt the AI.
- half_duplex: mic is muted while the AI is speaking (plus a short tail for room echo).
  Safe with built-in speakers, but the agent cannot interrupt the AI.
"""

from collections.abc import Callable
from typing import Literal

from app.audio.devices import AudioDevice
from app.audio.speaker_output import SpeakerOutput

EchoMode = Literal["half_duplex", "full_duplex"]


def mic_gate(
    mode: EchoMode, speaker: SpeakerOutput, tail_ms: int = 300
) -> Callable[[], bool] | None:
    """Return a `mute_when` function for MicInput, or None if the mic should stay live."""
    if mode == "full_duplex":
        return None
    return lambda: speaker.is_active(tail_ms)


def looks_like_speakers(device: AudioDevice) -> bool:
    """Heuristic: output device is loudspeakers (so mic will pick up what it plays)."""
    return "speaker" in device.name.casefold()
