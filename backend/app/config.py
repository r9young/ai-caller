"""Application settings loaded from environment variables and `.env`."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
    )

    # OpenAI
    openai_api_key: SecretStr | None = None
    # OpenAI Live: the voice model, plus an optional delegated (Responses) model
    openai_live_model: str = "gpt-live-1.1"
    openai_live_voice: str = "shida"
    openai_delegate_model: str | None = "gpt-6-luna"  # empty = no delegated model
    openai_delegate_reasoning: str = "medium"
    openai_delegate_web_search: bool = True
    openai_report_model: str = "gpt-6-luna"  # reads the transcript after the call

    # Audio devices (name or index as shown by `audio/devices.py`; None = system default)
    audio_input_device: str | None = None
    audio_output_device: str | None = None
    # half_duplex: mic muted while AI speaks (safe with speakers, no interruptions)
    # full_duplex: mic always live (needs headphones, agent can interrupt the AI)
    audio_echo_mode: Literal["half_duplex", "full_duplex"] = "half_duplex"
    audio_echo_tail_ms: int = 300
    # Operator controls (jump in / ask AI): their mic and headset. Empty = disabled.
    operator_input_device: str | None = None
    operator_output_device: str | None = None

    # Storage
    sessions_dir: Path = Field(default=BACKEND_DIR / "sessions")
    listings_dir: Path = Field(default=BACKEND_DIR / "data" / "listings")
    booklet_path: Path = Field(default=BACKEND_DIR / "data" / "booklet.yaml")

    # HTTP server
    host: str = "127.0.0.1"
    port: int = 8000
    server_reload: bool = False  # auto-restart on code changes; never during real calls
    cors_origins: list[str] = ["http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
