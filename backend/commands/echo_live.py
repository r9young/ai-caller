"""Live echo test: mic straight to the output (headphones only)."""

from app.audio.devices import AudioDevice
from app.audio.echo_mode import looks_like_speakers
from app.audio.mic_input import MicInput
from app.audio.speaker_output import SpeakerOutput
from commands.common import fail
from commands.level_meter import LevelMeter, show_meter, warn_if_silent


def echo_live(mic_dev: AudioDevice, out_dev: AudioDevice, seconds: float, force: bool) -> int:
    if looks_like_speakers(out_dev) and not force:
        fail(
            f"Refusing live passthrough to '{out_dev.name}': mic -> speakers will howl.\n"
            "Use headphones, run `--mode record`, or pass --force at low volume."
        )
        return 2
    meter = LevelMeter()
    with SpeakerOutput(out_dev) as speaker:

        def on_chunk(pcm: bytes) -> None:
            meter.feed(pcm)
            speaker.write(pcm)

        with MicInput(mic_dev, on_chunk) as mic:
            print(f"Live: speak into '{mic_dev.name}', listen on '{out_dev.name}'.")
            show_meter(meter, seconds, "mic")
        print(f"Output latency buffered at end: {speaker.buffered_ms:.0f} ms")
        print(f"Overflows: {mic.overflows}  Underflows: {speaker.underflows}")
    warn_if_silent(meter.peak)
    return 0
