"""Play several audio sources at once on one device (e.g. agent + AI into the operator's
headset). Each source has its own buffer; the audio callback adds them up."""

import threading

import numpy as np
import sounddevice as sd

from app.audio.devices import AudioDevice
from app.audio.pcm import CHANNELS, DTYPE, SAMPLE_RATE, frames_for_ms

MAX_BUFFER_S = 0.5  # per source; older audio is dropped so listening never lags behind


class MixedOutput:
    def __init__(self, device: AudioDevice, sources: tuple[str, ...]) -> None:
        self.device = device
        self._buffers = {s: np.zeros(0, dtype=np.int32) for s in sources}
        self._max = int(SAMPLE_RATE * MAX_BUFFER_S)
        self._lock = threading.Lock()
        self._stream: sd.RawOutputStream | None = None

    def write(self, source: str, pcm: bytes) -> None:
        samples = np.frombuffer(pcm, dtype=np.int16).astype(np.int32)
        with self._lock:
            buf = np.concatenate([self._buffers[source], samples])
            self._buffers[source] = buf[-self._max :]

    def clear(self, source: str) -> None:
        with self._lock:
            self._buffers[source] = np.zeros(0, dtype=np.int32)

    def pull(self, n: int) -> bytes:
        """The next n samples of the mix (silence where a source has nothing)."""
        mix = np.zeros(n, dtype=np.int32)
        with self._lock:
            for source, buf in self._buffers.items():
                take = buf[:n]
                mix[: len(take)] += take
                self._buffers[source] = buf[len(take) :]
        return np.clip(mix, -32768, 32767).astype(np.int16).tobytes()

    def _callback(self, outdata, frames, time_info, status) -> None:  # audio thread
        outdata[:] = self.pull(len(outdata) // 2)

    def __enter__(self) -> "MixedOutput":
        self._stream = sd.RawOutputStream(
            device=self.device.index,
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype=DTYPE,
            blocksize=frames_for_ms(20),
            callback=self._callback,
        )
        self._stream.start()
        return self

    def __exit__(self, *_: object) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
