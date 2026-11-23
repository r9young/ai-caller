import pytest

from bridge import monitor_device
from bridge.coreaudio import Device

OUTPUTS = ["BlackHole 2ch", "Multi-Output Device", "MacBook Pro Speakers", "USB KW1.0"]


@pytest.fixture(autouse=True)
def fake_devices(monkeypatch: pytest.MonkeyPatch) -> None:
    devices = [Device(i, n, False, True) for i, n in enumerate(OUTPUTS)]
    monkeypatch.setattr(monitor_device.ca, "list_devices", lambda: devices)


def test_prefers_a_headset_over_built_in_speakers() -> None:
    assert monitor_device.pick_monitor_device() == "USB KW1.0"


@pytest.mark.parametrize("unsafe", ["BlackHole 2ch", "Multi-Output Device"])
def test_refuses_cables_and_combined_devices(unsafe: str) -> None:
    with pytest.raises(ValueError, match="hear itself"):
        monitor_device.pick_monitor_device(unsafe)
