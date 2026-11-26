"""Bring incoming phone speech up to Aki's usual level in the headset mix."""

import numpy as np

from app.audio.pcm import SAMPLE_RATE

# Target the louder syllables, leaving room for peaks above their RMS level.
SPEECH_RMS = 0.14 * 32768
PEAK_LIMIT = 0.85 * 32768
MAX_GAIN = 200.0  # 46 dB covers very quiet calls on the virtual cable
RELEASE_DB_PER_SECOND = 12.0


class AgentMonitorLevel:
    def __init__(self) -> None:
        self._envelope = 0.0
        self._gain = 1.0

    def apply(self, pcm: bytes) -> bytes:
        if not pcm:
            return pcm
        samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float64)
        rms = float(np.sqrt(np.mean(samples**2)))
        # Follow loud syllables immediately, then decay through the gaps between words.
        decay = 10 ** (-RELEASE_DB_PER_SECOND * len(samples) / (20 * SAMPLE_RATE))
        self._envelope = max(rms, self._envelope * decay)
        gain = min(MAX_GAIN, SPEECH_RMS / max(self._envelope, 1.0))

        # Fade out the boost near the PCM16 noise floor (2 to 8 counts RMS).
        activity = min(1.0, max(0.0, (rms - 2.0) / 6.0))
        gain = 1.0 + activity * (gain - 1.0)
        # Bound both ends of the ramp so a suddenly loud caller can't clip the block.
        ceiling = PEAK_LIMIT / max(1.0, float(np.abs(samples).max()))
        start, self._gain = min(self._gain, ceiling), min(gain, ceiling)
        ramp = np.linspace(start, self._gain, len(samples))
        return np.rint(samples * ramp).astype(np.int16).tobytes()
