"""Capture microphone audio as PCM16 / mono / 24 kHz chunks.

Each captured block is passed to `on_chunk` (called from the audio thread, so it must be
quick and thread-safe). While muted -- explicitly or because `mute_when()` returns True --
the chunks are replaced with silence so the stream timeline stays continuous.
"""

import threading
from collections.abc import Callable
from typing import Any

import sounddevice as sd

from app.audio.devices import AudioDevice
from app.audio.pcm import CHANNELS, DTYPE, SAMPLE_RATE, frames_for_ms, silence


class MicInput:
    def __init__(
        self,
        device: AudioDevice,
        on_chunk: Callable[[bytes], None],
        *,
        sample_rate: int = SAMPLE_RATE,
        block_ms: int = 20,
        mute_when: Callable[[], bool] | None = None,
    ) -> None:
        self.device = device
        self.sample_rate = sample_rate
        self.block_frames = frames_for_ms(block_ms, sample_rate)
        self._on_chunk = on_chunk
        self._mute_when = mute_when
        self._muted = threading.Event()
        self._stream: sd.RawInputStream | None = None
        self.chunks_captured = 0
        self.chunks_muted = 0
        self.overflows = 0

    @property
    def muted(self) -> bool:
        return self._muted.is_set()

    def mute(self) -> None:
        self._muted.set()

    def unmute(self) -> None:
        self._muted.clear()

    def start(self) -> None:
        if self._stream is not None:
            return
        self._stream = sd.RawInputStream(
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

    def __enter__(self) -> "MicInput":
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()

    def _callback(self, indata: Any, frames: int, time_info: Any, status: Any) -> None:
        if status and status.input_overflow:
            self.overflows += 1
        data = bytes(indata)
        self.chunks_captured += 1
        if self.muted or (self._mute_when is not None and self._mute_when()):
            data = silence(len(data))
            self.chunks_muted += 1
        self._on_chunk(data)
