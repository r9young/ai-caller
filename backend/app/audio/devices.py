"""List the Mac's audio devices (via PortAudio / sounddevice).

Choosing which one to use from `.env` lives in `device_select.py`.
"""

from dataclasses import dataclass
from typing import Any, Literal

import sounddevice as sd

Kind = Literal["input", "output"]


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
