"""Pick a real output (headset/speakers) for listening in: never a cable."""

from bridge import coreaudio as ca

# Playing the monitor into any of these could feed the call back into the AI.
NOT_FOR_MONITOR = ("BlackHole", "Multi-Output", "Aggregate")


def is_safe(name: str) -> bool:
    return not any(bad in name for bad in NOT_FOR_MONITOR)


def pick_monitor_device(preferred: str | None = None) -> str:
    outputs = [d.name for d in ca.list_devices() if d.has_output]
    if preferred:
        if not is_safe(preferred):
            raise ValueError(f"Refusing to listen in on {preferred!r}: the AI could hear itself.")
        if preferred not in outputs:
            raise ValueError(f"No output named {preferred!r}. Outputs: {', '.join(outputs)}")
        return preferred
    real = [n for n in outputs if is_safe(n)]
    if not real:
        raise ValueError("No headset or speakers found for listening in.")
    return next((n for n in real if "MacBook" not in n), real[0])  # prefer a headset
