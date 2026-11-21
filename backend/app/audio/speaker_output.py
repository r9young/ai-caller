"""Play PCM16 / mono / 24 kHz audio (the AI's voice) on the output device.

`write()` queues audio; the audio thread plays it as soon as possible. `clear()` drops
everything not yet played -- used when the agent interrupts the AI.
"""

import threading
import time
from collections.abc import Callable
from typing import Any

import sounddevice as sd

from app.audio.devices import AudioDevice
from app.audio.pcm import CHANNELS, DTYPE, SAMPLE_RATE, SAMPLE_WIDTH, frames_for_ms


class SpeakerOutput:
    def __init__(
        self,
        device: AudioDevice,
        *,
        sample_rate: int = SAMPLE_RATE,
        block_ms: int = 20,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.device = device
        self.sample_rate = sample_rate
        self.block_frames = frames_for_ms(block_ms, sample_rate)
        self._clock = clock
        self._buffer = bytearray()
        self._lock = threading.Lock()
        self._last_audio_at: float | None = None
        self._stream: sd.RawOutputStream | None = None
        self.underflows = 0

    def start(self) -> None:
        if self._stream is not None:
            return
        self._stream = sd.RawOutputStream(
            device=self.device.index,
            samplerate=self.sample_rate,
            channels=CHANNELS,
            dtype=DTYPE,
            blocksize=self.block_frames,
            callback=self._callback,
        )
        self._stream.start()

    def stop(self) -> None:
        if self._stream is None:
            return
        self._stream.stop()
        self._stream.close()
        self._stream = None

    def __enter__(self) -> "SpeakerOutput":
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()

    def write(self, pcm: bytes) -> None:
        with self._lock:
            self._buffer.extend(pcm)

    def clear(self) -> None:
        with self._lock:
            self._buffer.clear()

    @property
    def buffered_ms(self) -> float:
        with self._lock:
            n = len(self._buffer)
        return n / SAMPLE_WIDTH / self.sample_rate * 1000

    def is_active(self, tail_ms: int = 0) -> bool:
        """True while audio is queued/playing, or within `tail_ms` after it ended."""
        with self._lock:
            if self._buffer:
                return True
            last = self._last_audio_at
        return last is not None and (self._clock() - last) * 1000 < tail_ms

    def wait_until_drained(self, timeout: float | None = None, poll: float = 0.02) -> bool:
        deadline = None if timeout is None else time.monotonic() + timeout
        while self.is_active():
            if deadline is not None and time.monotonic() > deadline:
                return False
            time.sleep(poll)
        return True

    def _callback(self, outdata: Any, frames: int, time_info: Any, status: Any) -> None:
        if status and status.output_underflow:
            self.underflows += 1
        n = len(outdata)
        with self._lock:
            chunk = bytes(self._buffer[:n])
            del self._buffer[:n]
            if chunk:
                self._last_audio_at = self._clock()
        outdata[: len(chunk)] = chunk
        if len(chunk) < n:
            outdata[len(chunk) :] = bytes(n - len(chunk))
