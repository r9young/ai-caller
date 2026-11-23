"""Record both sides of a call to WAV files (PCM16 / mono / 24 kHz, as streamed).

agent.wav: everything sent to the AI (the agent's side; silence while the mic is muted)
ai.wav:    everything the AI sent back (its voice, silence between turns)
Both streams run in real time from the start of the call, so they line up.
"""

import wave
from pathlib import Path

from app.audio.pcm import CHANNELS, SAMPLE_RATE, SAMPLE_WIDTH


def _open(path: Path) -> wave.Wave_write:
    w = wave.open(str(path), "wb")  # noqa: SIM115 - stays open for the call; see close()
    w.setnchannels(CHANNELS)
    w.setsampwidth(SAMPLE_WIDTH)
    w.setframerate(SAMPLE_RATE)
    return w


class CallRecorder:
    def __init__(self, folder: Path) -> None:
        self.agent_path = folder / "agent.wav"
        self.ai_path = folder / "ai.wav"
        self._agent = _open(self.agent_path)
        self._ai = _open(self.ai_path)

    def write_agent(self, pcm: bytes) -> None:
        self._agent.writeframes(pcm)

    def write_ai(self, pcm: bytes) -> None:
        self._ai.writeframes(pcm)

    def close(self) -> None:
        self._agent.close()
        self._ai.close()
