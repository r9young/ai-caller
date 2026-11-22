from typing import Any

import pytest

from app.audio import devices
from app.audio.device_select import DeviceSelectionError, resolve_device, select_devices
from app.config import Settings


def _dev(name: str, ins: int, outs: int) -> dict[str, Any]:
    return {
        "name": name,
        "max_input_channels": ins,
        "max_output_channels": outs,
        "default_samplerate": 48000.0,
    }


FAKE = [
    _dev("BlackHole 2ch", 2, 2),
    _dev("MacBook Pro Microphone", 1, 0),
    _dev("MacBook Pro Speakers", 0, 2),
    _dev("External Headphones", 0, 2),
    _dev("AirPods Pro", 1, 2),
]


@pytest.fixture(autouse=True)
def fake_devices(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(devices, "_query", lambda: (FAKE, 1, 2))


def test_list_filters_by_kind() -> None:
    assert [d.name for d in devices.list_input_devices()] == [
        "BlackHole 2ch",
        "MacBook Pro Microphone",
        "AirPods Pro",
    ]
    assert "MacBook Pro Microphone" not in [d.name for d in devices.list_output_devices()]


@pytest.mark.parametrize("spec", [None, "", "  "])
def test_empty_spec_uses_system_default(spec: str | None) -> None:
    assert resolve_device(spec, "input").name == "MacBook Pro Microphone"
    assert resolve_device(spec, "output").name == "MacBook Pro Speakers"


def test_index_spec() -> None:
    assert resolve_device("3", "output").name == "External Headphones"
    assert resolve_device(3, "output").name == "External Headphones"


def test_index_of_wrong_kind_is_rejected() -> None:
    with pytest.raises(DeviceSelectionError):
        resolve_device("2", "input")  # speakers have no input channels


def test_name_substring_is_case_insensitive() -> None:
    assert resolve_device("headphones", "output").name == "External Headphones"


def test_exact_name_wins_over_partial() -> None:
    assert resolve_device("blackhole 2ch", "output").name == "BlackHole 2ch"


def test_ambiguous_name_is_rejected() -> None:
    with pytest.raises(DeviceSelectionError, match="several"):
        resolve_device("pro", "output")  # Speakers + AirPods Pro


def test_unknown_name_is_rejected() -> None:
    with pytest.raises(DeviceSelectionError, match="No output device matches"):
        resolve_device("Zoom", "output")


def test_select_devices_from_settings() -> None:
    settings = Settings(
        _env_file=None, audio_input_device="MacBook Pro Microphone", audio_output_device="AirPods"
    )
    mic, out = select_devices(settings)
    assert mic.name == "MacBook Pro Microphone"
    assert out.name == "AirPods Pro"
