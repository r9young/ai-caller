"""Detect an agent starting to speak during public, full-duplex playback."""

import time

import numpy as np
import webrtcvad

from app.audio.pcm import SAMPLE_RATE, SAMPLE_WIDTH, is_silent

ONSET_FRAMES = 3  # 60 ms of speech, to ignore isolated clicks
RELEASE_FRAMES = 15  # keep listening through short pauses within a question (300 ms)
MAX_YIELD_S = 4.0  # even a stuck voice detector cannot hold back replies indefinitely
OUTPUT_PAUSE_BYTES = SAMPLE_RATE * SAMPLE_WIDTH * 350 // 1000


class SpeechInterruption:
    def __init__(self) -> None:
        self._vad = webrtcvad.Vad(2)
        self._voiced = 0
        self._quiet = 0
        self._overlap = False
        self._until = 0.0
        self._output_pause = 0
        self.last_speech = 0.0
        self.last_cut = 0.0

    def hear(self, pcm: bytes, playing: bool) -> bool:
        """Return True once per speech onset that began during AI playback."""
        if len(pcm) != 960:  # MicInput supplies 20 ms of 24 kHz PCM16
            return False
        # WebRTC accepts 8 kHz telephony audio. Average triples before decimating.
        samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float64)
        narrowband = samples.reshape(-1, 3).mean(axis=1).astype(np.int16).tobytes()
        # Short bursts of broadband line hiss can trigger WebRTC. Adjacent speech
        # samples are correlated, even at a low volume; white noise lacks that structure.
        speech = self._vad.is_speech(narrowband, 8000) and (
            abs(samples[:-1] @ samples[1:]) > 0.2 * (samples @ samples)
        )
        if speech:
            if self._voiced == 0:
                self._overlap = playing
            self._voiced += 1
            self._quiet = 0
            if self._voiced >= ONSET_FRAMES:
                self.last_speech = time.monotonic()
            if self._voiced == ONSET_FRAMES and self._overlap and playing:
                self.last_cut = self.last_speech
                self._until = self.last_speech + MAX_YIELD_S
                self._output_pause = 0
                return True
        else:
            self._quiet += 1
            if self._voiced < ONSET_FRAMES or self._quiet >= RELEASE_FRAMES:
                self._voiced = 0
                self._until = 0.0
        return False

    @property
    def yielding(self) -> bool:
        return time.monotonic() < self._until

    def suppress_output(self, pcm: bytes) -> bool:
        if not self.yielding:
            return False
        self._output_pause = self._output_pause + len(pcm) if is_silent(pcm) else 0
        if self._output_pause >= OUTPUT_PAUSE_BYTES:
            self._until = 0.0  # Live has yielded; a new reply must get through
        return True
