"""Minimal access to macOS Core Audio settings via ctypes (no extra installs).

What the bridge needs and PortAudio/sounddevice can't do:
- list devices with their Core Audio IDs
- read/set the system default input and output device (FaceTime follows these)
- read/set a device's volume and mute (BlackHole has a volume slider too)
"""

import ctypes
import ctypes.util
from dataclasses import dataclass
from typing import Literal

Scope = Literal["input", "output"]

_CA = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreAudio"))
_CF = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
_CF.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
_CF.CFStringGetCString.restype = ctypes.c_bool
_CF.CFRelease.argtypes = [ctypes.c_void_p]

_SYSTEM_OBJECT = 1
_UTF8 = 0x08000100


def _fourcc(code: str) -> int:
    return int.from_bytes(code.encode("ascii"), "big")


_SCOPES = {"global": _fourcc("glob"), "input": _fourcc("inpt"), "output": _fourcc("outp")}


class _Address(ctypes.Structure):
    _fields_ = [
        ("selector", ctypes.c_uint32),
        ("scope", ctypes.c_uint32),
        ("element", ctypes.c_uint32),
    ]


for _fn in (_CA.AudioObjectGetPropertyDataSize, _CA.AudioObjectGetPropertyData):
    _fn.restype = ctypes.c_int32
_CA.AudioObjectSetPropertyData.restype = ctypes.c_int32
_CA.AudioObjectHasProperty.restype = ctypes.c_bool


class CoreAudioError(RuntimeError):
    pass


def _addr(selector: str, scope: str = "global", element: int = 0) -> _Address:
    return _Address(_fourcc(selector), _SCOPES[scope], element)


def _has(obj: int, address: _Address) -> bool:
    return bool(_CA.AudioObjectHasProperty(ctypes.c_uint32(obj), ctypes.byref(address)))


def _size(obj: int, address: _Address) -> int:
    size = ctypes.c_uint32(0)
    status = _CA.AudioObjectGetPropertyDataSize(
        ctypes.c_uint32(obj), ctypes.byref(address), 0, None, ctypes.byref(size)
    )
    if status:
        raise CoreAudioError(f"get size failed (status {status})")
    return size.value


def _get(obj: int, address: _Address, buf: ctypes.Array | ctypes._SimpleCData) -> None:
    size = ctypes.c_uint32(ctypes.sizeof(buf))
    status = _CA.AudioObjectGetPropertyData(
        ctypes.c_uint32(obj), ctypes.byref(address), 0, None, ctypes.byref(size), ctypes.byref(buf)
    )
    if status:
        raise CoreAudioError(f"get property failed (status {status})")


def _set(obj: int, address: _Address, value: ctypes._SimpleCData) -> None:
    status = _CA.AudioObjectSetPropertyData(
        ctypes.c_uint32(obj),
        ctypes.byref(address),
        0,
        None,
        ctypes.c_uint32(ctypes.sizeof(value)),
        ctypes.byref(value),
    )
    if status:
        raise CoreAudioError(f"set property failed (status {status})")


@dataclass(frozen=True)
class Device:
    id: int
    name: str
    has_input: bool
    has_output: bool


def _name(device_id: int) -> str:
    ref = ctypes.c_void_p()
    _get(device_id, _addr("lnam"), ref)
    buf = ctypes.create_string_buffer(512)
    ok = _CF.CFStringGetCString(ref, buf, len(buf), _UTF8)
    _CF.CFRelease(ref)
    return buf.value.decode("utf-8") if ok else f"device {device_id}"


def _has_streams(device_id: int, scope: Scope) -> bool:
    address = _addr("stm#", scope)
    return _has(device_id, address) and _size(device_id, address) > 0


def list_devices() -> list[Device]:
    address = _addr("dev#")
    count = _size(_SYSTEM_OBJECT, address) // ctypes.sizeof(ctypes.c_uint32)
    ids = (ctypes.c_uint32 * count)()
    _get(_SYSTEM_OBJECT, address, ids)
    return [Device(i, _name(i), _has_streams(i, "input"), _has_streams(i, "output")) for i in ids]


def find_device(name: str) -> Device | None:
    return next((d for d in list_devices() if d.name == name), None)


# --- Default devices ----------------------------------------------------------------------
_DEFAULT = {"input": "dIn ", "output": "dOut"}


def get_default(scope: Scope) -> Device:
    value = ctypes.c_uint32()
    _get(_SYSTEM_OBJECT, _addr(_DEFAULT[scope]), value)
    device = next((d for d in list_devices() if d.id == value.value), None)
    if device is None:
        raise CoreAudioError(f"default {scope} device {value.value} not found")
    return device


def set_default(scope: Scope, device: Device) -> None:
    if not (device.has_input if scope == "input" else device.has_output):
        raise CoreAudioError(f"{device.name} has no {scope}")
    _set(_SYSTEM_OBJECT, _addr(_DEFAULT[scope]), ctypes.c_uint32(device.id))


# --- Volume and mute ----------------------------------------------------------------------
def get_volume(device: Device, scope: Scope) -> float | None:
    """Main volume 0.0-1.0, or None if the device has no main volume control."""
    address = _addr("volm", scope, 0)
    if not _has(device.id, address):
        return None
    value = ctypes.c_float()
    _get(device.id, address, value)
    return value.value


def set_volume(device: Device, scope: Scope, volume: float) -> None:
    _set(device.id, _addr("volm", scope, 0), ctypes.c_float(volume))


def get_mute(device: Device, scope: Scope) -> bool | None:
    address = _addr("mute", scope, 0)
    if not _has(device.id, address):
        return None
    value = ctypes.c_uint32()
    _get(device.id, address, value)
    return bool(value.value)


def set_mute(device: Device, scope: Scope, muted: bool) -> None:
    _set(device.id, _addr("mute", scope, 0), ctypes.c_uint32(int(muted)))
