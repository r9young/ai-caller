"""The two virtual cables between the Zoom call and the AI backend.

    AGENT cable (BlackHole 2ch):  Zoom speaker  ->  backend mic   (AI hears the agent)
    AI cable    (BlackHole 16ch): backend speaker -> Zoom mic     (agent hears the AI)

Two separate cables so the AI never hears its own voice coming back.
"""

from dataclasses import dataclass, field

from bridge import coreaudio as ca

AGENT_CABLE = "BlackHole 2ch"
AI_CABLE = "BlackHole 16ch"
CABLES = (AGENT_CABLE, AI_CABLE)


@dataclass
class CableStatus:
    name: str
    present: bool
    volumes: dict[str, float | None] = field(default_factory=dict)
    muted: dict[str, bool | None] = field(default_factory=dict)

    def problems(self) -> list[str]:
        if not self.present:
            return [f"{self.name} is not installed or not loaded"]
        out = [
            f"{self.name} {scope} volume is {v:.0%} (should be 100%)"
            for scope, v in self.volumes.items()
            if v is not None and v < 0.99
        ]
        out += [f"{self.name} {scope} is muted" for scope, m in self.muted.items() if m]
        return out


def check_cable(name: str) -> CableStatus:
    device = ca.find_device(name)
    if device is None:
        return CableStatus(name, present=False)
    return CableStatus(
        name,
        present=True,
        volumes={s: ca.get_volume(device, s) for s in ("output", "input")},
        muted={s: ca.get_mute(device, s) for s in ("output", "input")},
    )


def fix_cable(name: str) -> None:
    """Volume 100% and unmuted, on both sides of the cable."""
    device = ca.find_device(name)
    if device is None:
        raise LookupError(f"{name} not found")
    for scope in ("output", "input"):
        if ca.get_volume(device, scope) is not None:
            ca.set_volume(device, scope, 1.0)
        if ca.get_mute(device, scope) is not None:
            ca.set_mute(device, scope, False)


def ensure_cables() -> list[str]:
    """Fix what can be fixed; return problems that remain (e.g. a cable not installed)."""
    remaining = []
    for name in CABLES:
        status = check_cable(name)
        if status.present and status.problems():
            fix_cable(name)
            status = check_cable(name)
        remaining += status.problems()
    return remaining
