"""Listen in: play both sides of the call (agent + AI) to the operator's headset.

Only *reads* the two cables, so it never changes what the backend or Zoom hears.
"""

import sounddevice as sd

from bridge.cables import AGENT_CABLE, AI_CABLE
from bridge.loopback import sd_index
from bridge.mixer import Mixer

RATE = 48_000
BLOCK = 480  # 10 ms


class Monitor:
    def __init__(self, device: str) -> None:
        self.device = device
        self._mixer = Mixer(("agent", "ai"))
        self._streams = [
            self._input(AGENT_CABLE, "agent"),
            self._input(AI_CABLE, "ai"),
            sd.OutputStream(
                device=sd_index(device),
                samplerate=RATE,
                channels=1,
                dtype="float32",
                blocksize=BLOCK,
                callback=self._play,
            ),
        ]

    def _input(self, cable: str, source: str) -> sd.InputStream:
        return sd.InputStream(
            device=sd_index(cable),
            samplerate=RATE,
            channels=1,
            dtype="float32",
            blocksize=BLOCK,
            callback=lambda data, *_: self._mixer.push(source, data[:, 0]),
        )

    def _play(self, out, frames, time_info, status) -> None:  # audio thread
        out[:, 0] = self._mixer.pull(frames)

    def __enter__(self) -> "Monitor":
        for s in self._streams:
            s.start()
        return self

    def __exit__(self, *_: object) -> None:
        for s in self._streams:
            s.stop()
            s.close()
