"""macOS audio devices: list them, and read/fix their volume and mute.

BlackHole cables have a volume slider too; macOS sometimes resets it (e.g. to 56%),
which makes the AI barely hear the call. `cables.py` uses this to detect and fix that.
"""

import ctypes
from dataclasses import dataclass
from typing import Literal

from bridge.coreaudio_base import CF, SYSTEM_OBJECT, UTF8, addr, get, has, put, size

Scope = Literal["input", "output"]


@dataclass(frozen=True)
class Device:
    id: int
    name: str
    has_input: bool
    has_output: bool


def _name(device_id: int) -> str:
    ref = ctypes.c_void_p()
    get(device_id, addr("lnam"), ref)
    buf = ctypes.create_string_buffer(512)
    ok = CF.CFStringGetCString(ref, buf, len(buf), UTF8)
    CF.CFRelease(ref)
    return buf.value.decode("utf-8") if ok else f"device {device_id}"


def _has_streams(device_id: int, scope: Scope) -> bool:
    address = addr("stm#", scope)
    return has(device_id, address) and size(device_id, address) > 0


def list_devices() -> list[Device]:
    address = addr("dev#")
    ids = (ctypes.c_uint32 * (size(SYSTEM_OBJECT, address) // 4))()
    get(SYSTEM_OBJECT, address, ids)
    return [Device(i, _name(i), _has_streams(i, "input"), _has_streams(i, "output")) for i in ids]


def find_device(name: str) -> Device | None:
    return next((d for d in list_devices() if d.name == name), None)


def get_volume(device: Device, scope: Scope) -> float | None:
    """Main volume 0.0-1.0, or None if the device has no volume control."""
    address = addr("volm", scope, 0)
    if not has(device.id, address):
        return None
    value = ctypes.c_float()
    get(device.id, address, value)
    return value.value


def set_volume(device: Device, scope: Scope, volume: float) -> None:
    put(device.id, addr("volm", scope, 0), ctypes.c_float(volume))


def get_mute(device: Device, scope: Scope) -> bool | None:
    address = addr("mute", scope, 0)
    if not has(device.id, address):
        return None
    value = ctypes.c_uint32()
    get(device.id, address, value)
    return bool(value.value)


def set_mute(device: Device, scope: Scope, muted: bool) -> None:
    put(device.id, addr("mute", scope, 0), ctypes.c_uint32(int(muted)))
