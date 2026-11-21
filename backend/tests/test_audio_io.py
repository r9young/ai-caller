"""Audio I/O logic tested by calling the stream callbacks directly (no hardware)."""

import struct

from app.audio.devices import AudioDevice
from app.audio.echo_mode import looks_like_speakers, mic_gate
from app.audio.mic_input import MicInput
from app.audio.pcm import level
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


def test_level() -> None:
    assert level(b"") == 0.0
    assert level(pcm(0, 0, 0)) == 0.0
    assert abs(level(pcm(16384, -16384)) - 0.5) < 1e-9


def test_speaker_plays_queued_audio_then_silence() -> None:
    speaker = SpeakerOutput(PHONES)
    speaker.write(pcm(1, 2, 3))
    assert play(speaker, 4) == pcm(1, 2)
    assert play(speaker, 4) == pcm(3, 0)  # remainder padded with silence
    assert play(speaker, 4) == pcm(0, 0)


def test_speaker_clear_drops_unplayed_audio() -> None:
    speaker = SpeakerOutput(PHONES)
    speaker.write(pcm(1, 2, 3, 4))
    speaker.clear()
    assert speaker.buffered_ms == 0
    assert play(speaker, 4) == pcm(0, 0)


def test_speaker_is_active_with_tail() -> None:
    clock = FakeClock()
    speaker = SpeakerOutput(PHONES, clock=clock)
    assert not speaker.is_active(tail_ms=300)
    speaker.write(pcm(1, 2))
    assert speaker.is_active()
    play(speaker, 4)
    assert not speaker.is_active(tail_ms=0)
    clock.t += 0.2
    assert speaker.is_active(tail_ms=300)
    clock.t += 0.2
    assert not speaker.is_active(tail_ms=300)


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


def test_half_duplex_mutes_mic_while_speaker_active() -> None:
    clock = FakeClock()
    speaker = SpeakerOutput(SPK, clock=clock)
    got: list[bytes] = []
    mic = MicInput(MIC, got.append, mute_when=mic_gate("half_duplex", speaker, tail_ms=300))

    speaker.write(pcm(1, 1))
    mic._callback(pcm(9, 9), 2, None, None)  # AI talking -> muted
    play(speaker, 4)
    clock.t += 0.1
    mic._callback(pcm(9, 9), 2, None, None)  # within tail -> muted
    clock.t += 0.5
    mic._callback(pcm(9, 9), 2, None, None)  # after tail -> live
    assert got == [pcm(0, 0), pcm(0, 0), pcm(9, 9)]


def test_full_duplex_never_mutes() -> None:
    assert mic_gate("full_duplex", SpeakerOutput(PHONES)) is None


def test_looks_like_speakers() -> None:
    assert looks_like_speakers(SPK)
    assert not looks_like_speakers(PHONES)
