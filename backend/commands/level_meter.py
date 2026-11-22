"""A terminal level meter for mic tests."""

import threading
import time

from app.audio.pcm import level

SILENT_LEVEL = 0.002  # below this the mic is effectively not delivering audio


class LevelMeter:
    """Thread-safe running level/peak, fed from the audio thread."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.current = 0.0
        self.peak = 0.0

    def feed(self, pcm: bytes) -> None:
        lv = level(pcm)
        with self._lock:
            self.current = lv
            self.peak = max(self.peak, lv)

    def reset_peak(self) -> None:
        with self._lock:
            self.peak = 0.0

    def bar(self, width: int = 40) -> str:
        filled = min(width, int(self.current * width * 8))  # x8 so speech is visible
        return "#" * filled + "." * (width - filled)


def show_meter(meter: LevelMeter, seconds: float, label: str) -> None:
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0:
        print(f"\r{label} [{meter.bar()}] {left:4.1f}s ", end="", flush=True)
        time.sleep(0.05)
    print()


def warn_if_silent(peak: float) -> None:
    if peak < SILENT_LEVEL:
        print(
            "WARNING: the microphone delivered (almost) pure silence.\n"
            "  Check System Settings > Privacy & Security > Microphone and allow your\n"
            "  terminal / VS Code, then restart it."
        )
