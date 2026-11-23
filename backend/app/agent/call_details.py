"""What the page and meta.json show about a call's setup (model, voice, devices…)."""

from typing import Any

from app.agent.live_config import LiveConfig
from app.agent.questions import Property
from app.audio.devices import AudioDevice
from app.config import Settings


def call_details(
    config: LiveConfig,
    prop: Property,
    settings: Settings,
    mic: AudioDevice,
    out: AudioDevice,
    audio: Any = None,
) -> dict[str, Any]:
    op = getattr(audio, "operator", None)
    return {
        "property": prop.spoken(),
        "model": config.model,
        "voice": config.voice,
        "delegate_model": config.delegate_model,
        "web_search": bool(config.delegate_model and config.delegate_web_search),
        "input_device": mic.name,
        "output_device": out.name,
        "echo_mode": settings.audio_echo_mode,
        "operator": (
            {"mic": op.mic_name, "headset": op.headset_name, "can_talk": op.can_talk}
            if op
            else None
        ),
    }
