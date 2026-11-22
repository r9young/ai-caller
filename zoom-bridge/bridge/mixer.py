"""Thread-safe mix of several mono audio sources (for listening in on both sides)."""

import threading

import numpy as np

MAX_BUFFER = 48_000 // 5  # keep at most 200 ms per source; older audio is dropped


class Mixer:
    def __init__(self, sources: tuple[str, ...], max_buffer: int = MAX_BUFFER) -> None:
        self._buffers = {s: np.zeros(0, dtype=np.float32) for s in sources}
        self._max = max_buffer
        self._lock = threading.Lock()

    def push(self, source: str, samples: np.ndarray) -> None:
        with self._lock:
            buf = np.concatenate([self._buffers[source], samples.astype(np.float32)])
            self._buffers[source] = buf[-self._max :]

    def pull(self, n: int) -> np.ndarray:
        out = np.zeros(n, dtype=np.float32)
        with self._lock:
            for source, buf in self._buffers.items():
                take = buf[:n]
                out[: len(take)] += take
                self._buffers[source] = buf[len(take) :]
        return np.clip(out, -1.0, 1.0)
