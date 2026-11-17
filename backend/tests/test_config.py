from pathlib import Path

import pytest

from app.config import Settings


def test_defaults_without_env_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    settings = Settings(_env_file=None)
    assert settings.openai_api_key is None
    assert settings.audio_input_device is None
    assert settings.port == 8000


def test_reads_values_from_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "OPENAI_API_KEY=sk-test\nAUDIO_INPUT_DEVICE=MacBook Pro Microphone\n"
        f"SESSIONS_DIR={tmp_path / 'sessions'}\n"
    )
    settings = Settings(_env_file=env_file)
    assert settings.openai_api_key is not None
    assert settings.openai_api_key.get_secret_value() == "sk-test"
    assert settings.audio_input_device == "MacBook Pro Microphone"
    assert settings.sessions_dir == tmp_path / "sessions"


def test_blank_optional_settings_use_defaults(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=\nAUDIO_INPUT_DEVICE=\nAUDIO_OUTPUT_DEVICE=\n")
    for name in ("OPENAI_API_KEY", "AUDIO_INPUT_DEVICE", "AUDIO_OUTPUT_DEVICE"):
        monkeypatch.delenv(name, raising=False)

    settings = Settings(_env_file=env_file)

    assert settings.openai_api_key is None
    assert settings.audio_input_device is None
    assert settings.audio_output_device is None
