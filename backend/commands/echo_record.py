"""Record-then-playback echo test (safe on speakers)."""

import threading
import time

from app.audio.devices import AudioDevice
from app.audio.echo_mode import mic_gate
from app.audio.mic_input import MicInput
from app.audio.speaker_output import SpeakerOutput
from commands.level_meter import LevelMeter, show_meter, warn_if_silent


def echo_record(
    mic_dev: AudioDevice, out_dev: AudioDevice, seconds: float, echo_mode: str, tail_ms: int
) -> int:
    meter = LevelMeter()
    recorded = bytearray()
    recording = threading.Event()
    recording.set()

    with SpeakerOutput(out_dev) as speaker:

        def on_chunk(pcm: bytes) -> None:
            meter.feed(pcm)
            if recording.is_set():
                recorded.extend(pcm)

        gate = mic_gate(echo_mode, speaker, tail_ms)  # type: ignore[arg-type]
        with MicInput(mic_dev, on_chunk, mute_when=gate) as mic:
            print(f"1) Recording {seconds:.0f}s from '{mic_dev.name}' - say something.")
            show_meter(meter, seconds, "mic")
            recording.clear()
            record_peak = meter.peak

            print(f"2) Playing it back on '{out_dev.name}' (echo mode: {echo_mode}).")
            speaker.write(bytes(recorded))
            time.sleep(0.05)  # let any mic block captured before playback started finish
            meter.reset_peak()
            muted_before = mic.chunks_muted
            speaker.wait_until_drained(timeout=seconds + 5)
            # Stay inside the mute tail: after it ends the mic is live again by design.
            time.sleep(tail_ms / 2000)
            playback_peak = meter.peak
            muted_during = mic.chunks_muted - muted_before
            time.sleep(tail_ms / 2000)

        print()
        print(f"Recorded:              {len(recorded) / 2 / mic.sample_rate:.1f}s")
        print(f"Mic peak while talking: {record_peak:.3f}")
        if echo_mode == "half_duplex":
            ok = playback_peak == 0.0 and muted_during > 0
            print(f"Mic muted on playback:  {'yes' if ok else 'NO'} ({muted_during} chunks muted)")
        else:
            print(f"Mic peak on playback:   {playback_peak:.3f}  (echo picked up by the mic;")
            print("                        should be near 0 with headphones)")
        print(f"Overflows: {mic.overflows}  Underflows: {speaker.underflows}")
    warn_if_silent(record_peak)
    return 0
