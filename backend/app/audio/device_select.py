"""Choose the input (mic) and output device from a spec in `.env`.

A device spec (AUDIO_INPUT_DEVICE / AUDIO_OUTPUT_DEVICE) is:
- empty / None   -> the system default device
- an integer     -> the device index shown by `uv run python cli.py devices`
- any other text -> case-insensitive match on the device name
  (an exact name match wins; otherwise the text must match exactly one device)
"""

from app.audio.devices import AudioDevice, Kind, list_devices
from app.config import Settings


class DeviceSelectionError(ValueError):
    """Raised when a device spec does not resolve to exactly one usable device."""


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
