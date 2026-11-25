"""Listen in: play both sides of the call to the operator's headset.

Reads the AGENT cable (the agent's voice) and the AI cable (the AI's voice), mixes them,
and plays the mix on a monitor device. It only reads the cables, so it never changes
what the backend or the call hears.
"""

import threading

import numpy as np
import sounddevice as sd

from bridge.cables import AGENT_CABLE, AI_CABLE, sd_index

RATE = 48_000
BLOCK = 480  # 10 ms
MAX_BUFFER = RATE // 5  # keep at most 200 ms per source; older audio is dropped


class Mixer:
    """Thread-safe mix of several mono float32 sources."""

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


class Monitor:
    def __init__(
        self, device: str, agent_cable: str = AGENT_CABLE, ai_cable: str = AI_CABLE
    ) -> None:
        self.device = device
        self._mixer = Mixer(("agent", "ai"))
        self._streams = [
            self._input(agent_cable, "agent"),
            self._input(ai_cable, "ai"),
            sd.OutputStream(
                device=sd_index(device),
                samplerate=RATE,
                channels=1,
                dtype="float32",
                blocksize=BLOCK,
                callback=lambda out, frames, t, status: out.__setitem__(
                    (slice(None), 0), self._mixer.pull(frames)
                ),
            ),
        ]

    def _input(self, cable: str, source: str) -> sd.InputStream:
        return sd.InputStream(
            device=sd_index(cable),
            samplerate=RATE,
            channels=1,
            dtype="float32",
            blocksize=BLOCK,
            callback=lambda data, frames, t, status: self._mixer.push(source, data[:, 0]),
        )

    def start(self) -> None:
        for s in self._streams:
            s.start()

    def stop(self) -> None:
        for s in self._streams:
            s.stop()
            s.close()

    def __enter__(self) -> "Monitor":
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()
