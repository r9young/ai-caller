"""List audio devices and select the input (mic) and output (headphones) to use.

A device spec is what goes in `.env` (AUDIO_INPUT_DEVICE / AUDIO_OUTPUT_DEVICE):
- empty / None  -> the system default device
- an integer    -> the device index shown by `uv run python cli.py devices`
- any other text -> case-insensitive match on the device name
  (an exact name match wins; otherwise the text must match exactly one device)
"""

from dataclasses import dataclass
from typing import Any, Literal

import sounddevice as sd

from app.config import Settings

Kind = Literal["input", "output"]


class DeviceSelectionError(ValueError):
    """Raised when a device spec does not resolve to exactly one usable device."""


@dataclass(frozen=True)
class AudioDevice:
    index: int
    name: str
    max_input_channels: int
    max_output_channels: int
    default_samplerate: float
    is_default_input: bool = False
    is_default_output: bool = False

    def supports(self, kind: Kind) -> bool:
        channels = self.max_input_channels if kind == "input" else self.max_output_channels
        return channels > 0


def _query() -> tuple[list[dict[str, Any]], int, int]:
    """Raw device list plus default input/output indices from PortAudio."""
    default_in, default_out = sd.default.device
    return list(sd.query_devices()), int(default_in), int(default_out)


def list_devices() -> list[AudioDevice]:
    raw, default_in, default_out = _query()
    return [
        AudioDevice(
            index=i,
            name=str(d["name"]),
            max_input_channels=int(d["max_input_channels"]),
            max_output_channels=int(d["max_output_channels"]),
            default_samplerate=float(d["default_samplerate"]),
            is_default_input=i == default_in,
            is_default_output=i == default_out,
        )
        for i, d in enumerate(raw)
    ]


def list_input_devices() -> list[AudioDevice]:
    return [d for d in list_devices() if d.supports("input")]


def list_output_devices() -> list[AudioDevice]:
    return [d for d in list_devices() if d.supports("output")]


def resolve_device(spec: str | int | None, kind: Kind) -> AudioDevice:
    """Turn a device spec into a concrete device that supports `kind`."""
    candidates = [d for d in list_devices() if d.supports(kind)]
    if not candidates:
        raise DeviceSelectionError(f"No {kind} devices found.")

    if spec is None or (isinstance(spec, str) and not spec.strip()):
        for d in candidates:
            if d.is_default_input if kind == "input" else d.is_default_output:
                return d
        raise DeviceSelectionError(f"No default {kind} device is set.")

    text = str(spec).strip()
    if text.isdigit():
        index = int(text)
        for d in candidates:
            if d.index == index:
                return d
        raise DeviceSelectionError(f"Device index {index} is not a valid {kind} device.")

    needle = text.casefold()
    exact = [d for d in candidates if d.name.casefold() == needle]
    if len(exact) == 1:
        return exact[0]
    partial = [d for d in candidates if needle in d.name.casefold()]
    if len(partial) == 1:
        return partial[0]
    if not partial:
        names = ", ".join(d.name for d in candidates)
        raise DeviceSelectionError(f"No {kind} device matches {text!r}. Available: {names}")
    names = ", ".join(d.name for d in partial)
    raise DeviceSelectionError(f"{text!r} matches several {kind} devices: {names}")


def select_devices(settings: Settings) -> tuple[AudioDevice, AudioDevice]:
    """Return the (input, output) devices configured in settings."""
    return (
        resolve_device(settings.audio_input_device, "input"),
        resolve_device(settings.audio_output_device, "output"),
    )


def format_device_table(devices: list[AudioDevice]) -> str:
    lines = []
    for d in devices:
        marks = ("I" if d.is_default_input else " ") + ("O" if d.is_default_output else " ")
        lines.append(
            f"{marks} {d.index:>3}  {d.name}  "
            f"(in {d.max_input_channels}, out {d.max_output_channels}, "
            f"{d.default_samplerate:.0f} Hz)"
        )
    return "\n".join(lines)
