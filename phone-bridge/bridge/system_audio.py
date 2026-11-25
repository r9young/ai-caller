"""Point the Mac's default sound devices at the cables for a call, and put them back after.

FaceTime phone calls use the system default input and output. During a call:
    default output -> AGENT cable  (the agent's voice goes to the backend)
    default input  -> AI cable     (the AI's voice goes into the call)

The previous defaults are saved to a small file first, so `restore()` works even if
the bridge crashed in the middle of a call.
"""

import json
from pathlib import Path

from bridge import coreaudio as ca
from bridge.cables import AGENT_CABLE, AI_CABLE

STATE_FILE = Path(__file__).resolve().parent.parent / ".routing-state.json"


class RoutingError(RuntimeError):
    pass


def current_defaults() -> dict[str, str]:
    return {scope: ca.get_default(scope).name for scope in ("input", "output")}


def route_for_call(state_file: Path = STATE_FILE) -> dict[str, str]:
    """Save the current defaults (unless already saved) and route to the cables.

    Returns the saved (previous) defaults.
    """
    agent = ca.find_device(AGENT_CABLE)
    ai = ca.find_device(AI_CABLE)
    if agent is None or ai is None:
        raise RoutingError(f"Need both {AGENT_CABLE} and {AI_CABLE} installed.")
    if state_file.exists():
        saved = json.loads(state_file.read_text())  # keep the original, pre-call defaults
    else:
        saved = current_defaults()
        state_file.write_text(json.dumps(saved, indent=2))
    ca.set_default("output", agent)
    ca.set_default("input", ai)
    return saved


def restore(state_file: Path = STATE_FILE) -> dict[str, str] | None:
    """Put back the defaults saved by `route_for_call`. Returns them, or None if none saved."""
    if not state_file.exists():
        return None
    saved: dict[str, str] = json.loads(state_file.read_text())
    missing = []
    for scope, name in saved.items():
        device = ca.find_device(name)
        if device is None:
            missing.append(name)
            continue
        ca.set_default(scope, device)  # type: ignore[arg-type]
    state_file.unlink()
    if missing:
        raise RoutingError(f"Could not restore (device gone): {', '.join(missing)}")
    return saved
