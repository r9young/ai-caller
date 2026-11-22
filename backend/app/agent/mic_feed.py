"""Hands mic audio from the audio thread to the asyncio loop that sends it to Live."""

import asyncio

from app.audio.pcm import level

MIC_QUEUE_CHUNKS = 250  # ~5 s of 20 ms chunks; older audio is dropped if Live falls behind


class MicFeed:
    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop
        self.queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=MIC_QUEUE_CHUNKS)
        self.level = 0.0  # latest mic level, for the UI meter

    def on_mic(self, pcm: bytes) -> None:
        """MicInput callback (runs on the audio thread)."""
        self.level = level(pcm)
        self._loop.call_soon_threadsafe(self._enqueue, pcm)

    def _enqueue(self, pcm: bytes) -> None:
        if self.queue.full():
            self.queue.get_nowait()
        self.queue.put_nowait(pcm)
