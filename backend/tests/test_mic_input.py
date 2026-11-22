"""Mic input + echo gating, tested by calling the stream callbacks directly (no hardware)."""

import struct

from app.audio.devices import AudioDevice
from app.audio.echo_mode import mic_gate
from app.audio.mic_input import MicInput
from app.audio.speaker_output import SpeakerOutput

MIC = AudioDevice(1, "MacBook Pro Microphone", 1, 0, 48000.0)
SPK = AudioDevice(2, "MacBook Pro Speakers", 0, 2, 48000.0)
PHONES = AudioDevice(3, "External Headphones", 0, 2, 48000.0)


class FakeClock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def pcm(*samples: int) -> bytes:
    return struct.pack(f"<{len(samples)}h", *samples)


def play(speaker: SpeakerOutput, n_bytes: int) -> bytes:
    out = bytearray(b"\xff" * n_bytes)
    speaker._callback(out, n_bytes // 2, None, None)
    return bytes(out)


def test_mic_passes_chunks_through() -> None:
    got: list[bytes] = []
    mic = MicInput(MIC, got.append)
    mic._callback(pcm(5, 6), 2, None, None)
    assert got == [pcm(5, 6)]


def test_mic_explicit_mute_sends_silence() -> None:
    got: list[bytes] = []
    mic = MicInput(MIC, got.append)
    mic.mute()
    mic._callback(pcm(5, 6), 2, None, None)
    mic.unmute()
    mic._callback(pcm(7, 8), 2, None, None)
    assert got == [pcm(0, 0), pcm(7, 8)]
    assert mic.chunks_muted == 1


def test_full_duplex_never_mutes() -> None:
    assert mic_gate("full_duplex", SpeakerOutput(PHONES)) is None
