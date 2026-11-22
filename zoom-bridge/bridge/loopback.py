"""Checks that a cable really carries sound, the way a call uses it (separate programs)."""

import subprocess
import sys
import time

import numpy as np
import sounddevice as sd

RATE = 48_000
LEVEL = 0.3  # test tone amplitude; its RMS is ~0.212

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
    """Play a tone into the cable from another process, measure it at the cable's input.

    Returns heard level / sent level (about 1.0 when the cable is healthy).
    """
    chunks: list[np.ndarray] = []
    stream = sd.InputStream(
        device=sd_index(name),
        samplerate=RATE,
        channels=1,
        dtype="float32",
        callback=lambda data, frames, t, status: chunks.append(data.copy()),
    )
    with stream:
        time.sleep(0.2)
        args = [sys.executable, "-c", _PLAYER, name, str(seconds), str(RATE), str(LEVEL)]
        subprocess.run(args, check=True, capture_output=True)
        time.sleep(0.2)
    if not chunks:
        return 0.0
    audio = np.concatenate(chunks)[:, 0].astype(np.float64)
    window = int(RATE * seconds * 0.8)  # loudest window, so start-up and tail don't count
    power = np.convolve(audio**2, np.ones(window) / window, mode="valid")
    heard = float(np.sqrt(power.max())) if power.size else 0.0
    return heard / (LEVEL / np.sqrt(2))
