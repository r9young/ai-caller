"""Terminal test harness for the backend (no frontend needed).

Usage:
    uv run python cli.py devices              # list audio devices, show which ones .env selects
    uv run python cli.py echo                 # audio round-trip test (mode depends on .env)
    uv run python cli.py echo --mode record   # record a few seconds, then play them back
    uv run python cli.py echo --mode live     # live mic -> output passthrough (headphones only)
    uv run python cli.py say                  # connect to OpenAI Live; AI speaks one sentence
"""

import argparse
import asyncio
import sys
import threading
import time

from app.agent.live_session import (
    AiAudio,
    AiTranscriptDelta,
    LiveConfig,
    LiveSessionError,
    LiveVoiceSession,
    SessionClosed,
    SessionError,
    SessionInfo,
)
from app.audio.devices import DeviceSelectionError, format_device_table, list_devices
from app.audio.devices import select_devices as select_audio_devices
from app.audio.echo_mode import looks_like_speakers, mic_gate
from app.audio.mic_input import MicInput
from app.audio.pcm import level
from app.audio.speaker_output import SpeakerOutput
from app.config import get_settings

SILENT_LEVEL = 0.002  # below this the mic is effectively not delivering audio
VOICE_LEVEL = 0.005  # AI output above this counts as speech (Live streams silence too)


def cmd_devices(_: argparse.Namespace) -> int:
    print("Audio devices (I = system default input, O = system default output):")
    print(format_device_table(list_devices()))
    print()
    try:
        mic, out = select_audio_devices(get_settings())
    except DeviceSelectionError as e:
        print(f"Selection error: {e}", file=sys.stderr)
        return 1
    print(f"Selected input:  [{mic.index}] {mic.name}")
    print(f"Selected output: [{out.index}] {out.name}")
    print(f"Echo mode:       {get_settings().audio_echo_mode}")
    return 0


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


def _show_meter(meter: LevelMeter, seconds: float, label: str) -> None:
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0:
        print(f"\r{label} [{meter.bar()}] {left:4.1f}s ", end="", flush=True)
        time.sleep(0.05)
    print()


def _warn_if_silent(peak: float) -> None:
    if peak < SILENT_LEVEL:
        print(
            "WARNING: the microphone delivered (almost) pure silence.\n"
            "  Check System Settings > Privacy & Security > Microphone and allow your\n"
            "  terminal / VS Code, then restart it."
        )


def echo_live(mic_dev, out_dev, seconds: float, force: bool) -> int:
    if looks_like_speakers(out_dev) and not force:
        print(
            f"Refusing live passthrough to '{out_dev.name}': mic -> speakers will howl.\n"
            "Use headphones, run `--mode record`, or pass --force at low volume.",
            file=sys.stderr,
        )
        return 2
    meter = LevelMeter()
    with SpeakerOutput(out_dev) as speaker:

        def on_chunk(pcm: bytes) -> None:
            meter.feed(pcm)
            speaker.write(pcm)

        with MicInput(mic_dev, on_chunk) as mic:
            print(f"Live: speak into '{mic_dev.name}', listen on '{out_dev.name}'.")
            _show_meter(meter, seconds, "mic")
        print(f"Output latency buffered at end: {speaker.buffered_ms:.0f} ms")
        print(f"Overflows: {mic.overflows}  Underflows: {speaker.underflows}")
    _warn_if_silent(meter.peak)
    return 0


def echo_record(mic_dev, out_dev, seconds: float, echo_mode: str, tail_ms: int) -> int:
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
            _show_meter(meter, seconds, "mic")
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
    _warn_if_silent(record_peak)
    return 0


def cmd_echo(args: argparse.Namespace) -> int:
    settings = get_settings()
    try:
        mic_dev, out_dev = select_audio_devices(settings)
    except DeviceSelectionError as e:
        print(f"Selection error: {e}", file=sys.stderr)
        return 1
    mode = args.mode or ("live" if settings.audio_echo_mode == "full_duplex" else "record")
    if mode == "live":
        return echo_live(mic_dev, out_dev, args.seconds or 10, args.force)
    return echo_record(
        mic_dev, out_dev, args.seconds or 5, settings.audio_echo_mode, settings.audio_echo_tail_ms
    )


OPENING_LINE = (
    "お忙しいところ失礼いたします。AIアシスタントです。"
    "物件の空室状況についてお伺いしてもよろしいでしょうか。"
)
SAY_INSTRUCTIONS = (
    "You are a polite Japanese-speaking AI assistant calling a real estate agent. "
    "Always speak natural, polite business Japanese (敬語)."
)


async def _say(text: str, timeout: float, quiet_after: float = 2.0) -> int:
    settings = get_settings()
    key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else ""
    if not key:
        print("OPENAI_API_KEY is not set. Add it to backend/.env and try again.", file=sys.stderr)
        return 1
    try:
        _, out_dev = select_audio_devices(settings)
    except DeviceSelectionError as e:
        print(f"Selection error: {e}", file=sys.stderr)
        return 1

    config = LiveConfig(
        api_key=key,
        instructions=SAY_INSTRUCTIONS,
        model=settings.openai_live_model,
        voice=settings.openai_live_voice,
        delegate_model=settings.openai_delegate_model or None,
        delegate_reasoning=settings.openai_delegate_reasoning,
        delegate_web_search=settings.openai_delegate_web_search,
    )
    transcript: list[str] = []
    audio_bytes = 0
    print(f"Connecting to OpenAI Live ({config.model}, voice {config.voice})...")
    with SpeakerOutput(out_dev) as speaker:
        try:
            async with LiveVoiceSession(config) as live:
                print(f"Connected (session {live.session_id}). AI speaking on '{out_dev.name}'...")
                await live.say(f"Say exactly this sentence, in Japanese, and nothing else: {text}")

                async def feed_silence() -> None:
                    # Live needs a continuous input stream (like an open phone line).
                    chunk = bytes(960)  # 20 ms of silence
                    while True:
                        await live.send_audio(chunk)
                        await asyncio.sleep(0.02)

                async def consume() -> int:
                    nonlocal audio_bytes
                    # Live streams output audio continuously (silence too), so "done" means
                    # no audible audio for `quiet_after` seconds after the AI started talking.
                    last_voice: float | None = None
                    async for event in live.events():
                        if isinstance(event, AiAudio):
                            speaker.write(event.pcm)
                            if level(event.pcm) > VOICE_LEVEL:
                                last_voice = time.monotonic()
                                audio_bytes += len(event.pcm)
                            elif last_voice and time.monotonic() - last_voice > quiet_after:
                                return 0
                        elif isinstance(event, AiTranscriptDelta):
                            transcript.append(event.text)
                        elif isinstance(event, SessionInfo):
                            print(f"Info: {event.message}")
                        elif isinstance(event, SessionError):
                            print(f"Live error: {event.message}", file=sys.stderr)
                            return 1
                        elif isinstance(event, SessionClosed):
                            print(f"Session closed: {event.reason}")
                            break
                    return 0 if audio_bytes else 1

                feeder = asyncio.create_task(feed_silence())
                try:
                    code = await asyncio.wait_for(consume(), timeout)
                except TimeoutError:
                    print(f"Timed out after {timeout:.0f}s waiting for the AI.", file=sys.stderr)
                    code = 1
                finally:
                    feeder.cancel()
        except LiveSessionError as e:
            print(f"Could not start Live session: {e}", file=sys.stderr)
            return 1
        await asyncio.to_thread(speaker.wait_until_drained, 30)

    print(f"AI said:  {''.join(transcript) or '(no transcript)'}")
    print(f"Speech:   {audio_bytes / 2 / 24000:.1f}s of audible AI audio")
    if audio_bytes == 0:
        print("No audio was received from the AI.", file=sys.stderr)
        code = 1
    return code


def cmd_say(args: argparse.Namespace) -> int:
    return asyncio.run(_say(args.text, args.timeout))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AI Caller backend test harness")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("devices", help="list and select audio devices").set_defaults(func=cmd_devices)

    echo = sub.add_parser("echo", help="audio round-trip test (mic -> output)")
    echo.add_argument("--mode", choices=["live", "record"], help="default: from AUDIO_ECHO_MODE")
    echo.add_argument("--seconds", type=float, help="duration (live: 10, record: 5)")
    echo.add_argument("--force", action="store_true", help="allow live mode on speakers")
    echo.set_defaults(func=cmd_echo)

    say = sub.add_parser("say", help="connect to OpenAI Live; AI speaks one sentence")
    say.add_argument("--text", default=OPENING_LINE, help="Japanese sentence for the AI to say")
    say.add_argument("--timeout", type=float, default=30, help="seconds to wait for the AI")
    say.set_defaults(func=cmd_say)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
