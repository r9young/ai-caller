"""Small helpers shared by the CLI commands."""

import sys

from app.audio.device_select import DeviceSelectionError, select_devices
from app.audio.devices import AudioDevice
from app.config import Settings


def fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def pick_devices(settings: Settings) -> tuple[AudioDevice, AudioDevice] | None:
    """(mic, output) from settings, or None after printing why selection failed."""
    try:
        return select_devices(settings)
    except DeviceSelectionError as e:
        fail(f"Selection error: {e}")
        return None


def api_key(settings: Settings) -> str:
    return settings.openai_api_key.get_secret_value() if settings.openai_api_key else ""
