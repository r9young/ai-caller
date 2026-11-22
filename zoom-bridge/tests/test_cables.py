"""Cable checks and fixes, with a fake Core Audio layer (no hardware)."""

import pytest

from bridge import cables
from bridge.coreaudio import Device


class FakeCoreAudio:
    def __init__(self, names: list[str]) -> None:
        self.devices = {n: Device(i, n, True, True) for i, n in enumerate(names)}
        self.volume = dict.fromkeys(names, 1.0) | {"BlackHole 2ch": 0.56}

    def find_device(self, name: str) -> Device | None:
        return self.devices.get(name)

    def get_volume(self, device: Device, scope: str) -> float:
        return self.volume[device.name]

    def set_volume(self, device: Device, scope: str, volume: float) -> None:
        self.volume[device.name] = volume

    def get_mute(self, device: Device, scope: str) -> bool:
        return False

    def set_mute(self, device: Device, scope: str, muted: bool) -> None:
        pass


def use(monkeypatch: pytest.MonkeyPatch, names: list[str]) -> FakeCoreAudio:
    fake = FakeCoreAudio(names)
    monkeypatch.setattr(cables, "ca", fake)
    return fake


def test_low_volume_is_fixed_automatically(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = use(monkeypatch, ["BlackHole 2ch", "BlackHole 16ch"])
    assert any("56%" in p for p in cables.check_cable("BlackHole 2ch").problems())
    assert cables.ensure_cables() == []
    assert fake.volume["BlackHole 2ch"] == 1.0


def test_missing_cable_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    use(monkeypatch, ["BlackHole 2ch"])
    assert cables.ensure_cables() == ["BlackHole 16ch is not installed or not loaded"]
