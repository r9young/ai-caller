"""The two virtual cables that connect the phone call and the AI backend.

    AGENT cable (BlackHole 2ch):  FaceTime call output  ->  backend mic input
    AI cable    (BlackHole 16ch): backend speaker output ->  FaceTime call mic

Two separate cables so the AI never hears its own voice coming back.
"""

import subprocess
import sys
import time
from dataclasses import dataclass, field

import numpy as np
import sounddevice as sd

from bridge import coreaudio as ca

AGENT_CABLE = "BlackHole 2ch"
AI_CABLE = "BlackHole 16ch"
CABLES = (AGENT_CABLE, AI_CABLE)

TEST_RATE = 48_000
TEST_LEVEL = 0.3  # tone amplitude; its RMS is ~0.212
MIN_LOOPBACK_RATIO = 0.5  # heard back at less than half the sent level = problem


@dataclass
class CableStatus:
    name: str
    present: bool
    volumes: dict[str, float | None] = field(default_factory=dict)  # scope -> 0..1
    muted: dict[str, bool | None] = field(default_factory=dict)

    def problems(self) -> list[str]:
        if not self.present:
            return [f"{self.name} is not installed or not loaded"]
        out = []
        for scope, volume in self.volumes.items():
            if volume is not None and volume < 0.99:
                out.append(f"{self.name} {scope} volume is {volume:.0%} (should be 100%)")
        for scope, muted in self.muted.items():
            if muted:
                out.append(f"{self.name} {scope} is muted")
        return out


def check_cable(name: str) -> CableStatus:
    device = ca.find_device(name)
    if device is None:
        return CableStatus(name, present=False)
    return CableStatus(
        name,
        present=True,
        volumes={s: ca.get_volume(device, s) for s in ("output", "input")},
        muted={s: ca.get_mute(device, s) for s in ("output", "input")},
    )


def fix_cable(name: str) -> None:
    """Set volume to 100% and unmute, on both sides of the cable."""
    device = ca.find_device(name)
    if device is None:
        raise ca.CoreAudioError(f"{name} not found")
    for scope in ("output", "input"):
        if ca.get_volume(device, scope) is not None:
            ca.set_volume(device, scope, 1.0)
        if ca.get_mute(device, scope) is not None:
            ca.set_mute(device, scope, False)


_PLAYER = """
import sys, numpy as np, sounddevice as sd
name, seconds, rate, level = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
t = np.arange(int(rate * seconds)) / rate
sd.play((level * np.sin(2 * np.pi * 1000 * t)).astype(np.float32), rate, device=name)
sd.wait()
"""


def sd_index(name: str) -> int:
    for i, d in enumerate(sd.query_devices()):
        if d["name"] == name:
            return i
    raise ValueError(f"{name} not found by PortAudio")


def loopback_ratio(name: str, seconds: float = 1.0) -> float:
    """Play a tone into the cable from another process and measure it at the cable's input.

    Returns heard level / sent level (about 1.0 when the cable is healthy).
    """
    chunks: list[np.ndarray] = []
    stream = sd.InputStream(
        device=sd_index(name),
        samplerate=TEST_RATE,
        channels=1,
        dtype="float32",
        callback=lambda data, frames, t, status: chunks.append(data.copy()),
    )
    with stream:
        time.sleep(0.2)
        subprocess.run(
            [sys.executable, "-c", _PLAYER, name, str(seconds), str(TEST_RATE), str(TEST_LEVEL)],
            check=True,
            capture_output=True,
        )
        time.sleep(0.2)
    if not chunks:
        return 0.0
    audio = np.concatenate(chunks)[:, 0]
    # Measure over the loudest `seconds` window, so start-up and tail don't count.
    window = int(TEST_RATE * seconds * 0.8)
    power = np.convolve(audio.astype(np.float64) ** 2, np.ones(window) / window, mode="valid")
    heard = float(np.sqrt(power.max())) if power.size else 0.0
    return heard / (TEST_LEVEL / np.sqrt(2))
