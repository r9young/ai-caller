"""Settings for an OpenAI Live session, and the `session.start` payload built from them.

The Live model is the voice: it listens, speaks, and handles turn-taking. When a task
needs more thought (or tools such as web search) it can delegate to a Responses model
("delegated model") that the Live session manages on the server.
"""

from dataclasses import dataclass
from typing import Any

from app.audio.pcm import SAMPLE_RATE
from app.config import Settings


@dataclass(frozen=True)
class LiveConfig:
    api_key: str
    instructions: str
    model: str = "gpt-live-1.1"
    voice: str = "shida"
    delegate_model: str | None = "gpt-6-luna"  # None = no delegated model
    delegate_reasoning: str = "medium"
    delegate_web_search: bool = True


def live_config_from(settings: Settings, instructions: str) -> LiveConfig:
    key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else ""
    return LiveConfig(
        api_key=key,
        instructions=instructions,
        model=settings.openai_live_model,
        voice=settings.openai_live_voice,
        delegate_model=settings.openai_delegate_model or None,
        delegate_reasoning=settings.openai_delegate_reasoning,
        delegate_web_search=settings.openai_delegate_web_search,
    )


def build_session_config(config: LiveConfig) -> dict[str, Any]:
    """The `session.start` payload."""
    session: dict[str, Any] = {
        "model": config.model,
        "instructions": config.instructions,
        "audio": {
            "format": {"type": "audio/pcm", "rate": SAMPLE_RATE},  # matches app.audio
            "output": {"voice": config.voice},
        },
    }
    if config.delegate_model:
        session["delegation"] = {
            "type": "responses",
            "responses": {
                "model": config.delegate_model,
                "reasoning": {"effort": config.delegate_reasoning},
                "tools": [{"type": "web_search"}] if config.delegate_web_search else [],
            },
        }
    return session
