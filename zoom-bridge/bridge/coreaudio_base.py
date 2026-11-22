"""Low-level ctypes plumbing for macOS Core Audio properties (no extra installs)."""

import ctypes
import ctypes.util

CA = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreAudio"))
CF = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
CF.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
CF.CFStringGetCString.restype = ctypes.c_bool
CF.CFRelease.argtypes = [ctypes.c_void_p]
CA.AudioObjectGetPropertyDataSize.restype = ctypes.c_int32
CA.AudioObjectGetPropertyData.restype = ctypes.c_int32
CA.AudioObjectSetPropertyData.restype = ctypes.c_int32
CA.AudioObjectHasProperty.restype = ctypes.c_bool

SYSTEM_OBJECT = 1
UTF8 = 0x08000100


class CoreAudioError(RuntimeError):
    pass


class Address(ctypes.Structure):
    _fields_ = [
        ("selector", ctypes.c_uint32),
        ("scope", ctypes.c_uint32),
        ("element", ctypes.c_uint32),
    ]


def fourcc(code: str) -> int:
    return int.from_bytes(code.encode("ascii"), "big")


SCOPES = {"global": fourcc("glob"), "input": fourcc("inpt"), "output": fourcc("outp")}


def addr(selector: str, scope: str = "global", element: int = 0) -> Address:
    return Address(fourcc(selector), SCOPES[scope], element)


def has(obj: int, address: Address) -> bool:
    return bool(CA.AudioObjectHasProperty(ctypes.c_uint32(obj), ctypes.byref(address)))


def size(obj: int, address: Address) -> int:
    out = ctypes.c_uint32(0)
    status = CA.AudioObjectGetPropertyDataSize(
        ctypes.c_uint32(obj), ctypes.byref(address), 0, None, ctypes.byref(out)
    )
    if status:
        raise CoreAudioError(f"get size failed (status {status})")
    return out.value


def get(obj: int, address: Address, buf: ctypes.Array | ctypes._SimpleCData) -> None:
    n = ctypes.c_uint32(ctypes.sizeof(buf))
    status = CA.AudioObjectGetPropertyData(
        ctypes.c_uint32(obj), ctypes.byref(address), 0, None, ctypes.byref(n), ctypes.byref(buf)
    )
    if status:
        raise CoreAudioError(f"get property failed (status {status})")


def put(obj: int, address: Address, value: ctypes._SimpleCData) -> None:
    status = CA.AudioObjectSetPropertyData(
        ctypes.c_uint32(obj),
        ctypes.byref(address),
        0,
        None,
        ctypes.c_uint32(ctypes.sizeof(value)),
        ctypes.byref(value),
    )
    if status:
        raise CoreAudioError(f"set property failed (status {status})")
