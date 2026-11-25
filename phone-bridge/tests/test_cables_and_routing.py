"""Cable status and routing/restore, with a fake Core Audio layer (no hardware)."""

import json
from pathlib import Path

import pytest

from bridge import cables, system_audio
from bridge.coreaudio import Device

DEVICES = {
    "BlackHole 2ch": Device(1, "BlackHole 2ch", True, True),
    "BlackHole 16ch": Device(2, "BlackHole 16ch", True, True),
    "MacBook Pro Microphone": Device(3, "MacBook Pro Microphone", True, False),
    "USB KW1.0": Device(4, "USB KW1.0", True, True),
}


class FakeCoreAudio:
    def __init__(self) -> None:
        self.defaults = {"input": "MacBook Pro Microphone", "output": "USB KW1.0"}
        self.volume = {"BlackHole 2ch": 0.56, "BlackHole 16ch": 1.0}

    def find_device(self, name: str) -> Device | None:
        return DEVICES.get(name)

    def get_default(self, scope: str) -> Device:
        return DEVICES[self.defaults[scope]]

    def set_default(self, scope: str, device: Device) -> None:
        self.defaults[scope] = device.name

    def get_volume(self, device: Device, scope: str) -> float:
        return self.volume[device.name]

    def set_volume(self, device: Device, scope: str, volume: float) -> None:
        self.volume[device.name] = volume

    def get_mute(self, device: Device, scope: str) -> bool:
        return False

    def set_mute(self, device: Device, scope: str, muted: bool) -> None:
        pass


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeCoreAudio:
    f = FakeCoreAudio()
    monkeypatch.setattr(cables, "ca", f)
    monkeypatch.setattr(system_audio, "ca", f)
    return f


def test_low_volume_is_a_problem_and_fix_sets_100(fake: FakeCoreAudio) -> None:
    assert any("56%" in p for p in cables.check_cable("BlackHole 2ch").problems())
    cables.fix_cable("BlackHole 2ch")
    assert cables.check_cable("BlackHole 2ch").problems() == []


def test_missing_cable_is_a_problem(fake: FakeCoreAudio) -> None:
    assert cables.check_cable("BlackHole 64ch").problems() == [
        "BlackHole 64ch is not installed or not loaded"
    ]


def test_route_then_restore(fake: FakeCoreAudio, tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    saved = system_audio.route_for_call(state)
    assert saved == {"input": "MacBook Pro Microphone", "output": "USB KW1.0"}
    assert fake.defaults == {"input": "BlackHole 16ch", "output": "BlackHole 2ch"}
    assert json.loads(state.read_text()) == saved

    assert system_audio.restore(state) == saved
    assert fake.defaults == saved
    assert not state.exists()
    assert system_audio.restore(state) is None  # nothing left to restore


def test_routing_twice_keeps_the_original_defaults(fake: FakeCoreAudio, tmp_path: Path) -> None:
    state = tmp_path / "state.json"
    system_audio.route_for_call(state)
    system_audio.route_for_call(state)  # e.g. a second call after a crash
    system_audio.restore(state)
    assert fake.defaults == {"input": "MacBook Pro Microphone", "output": "USB KW1.0"}
