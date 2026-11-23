from cli import main
from commands.backend import BACKEND_DIR, BACKEND_ENV


def test_backend_is_wired_to_the_cables() -> None:
    assert BACKEND_ENV == {
        "AUDIO_INPUT_DEVICE": "BlackHole 2ch",
        "AUDIO_OUTPUT_DEVICE": "BlackHole 16ch",
        "AUDIO_ECHO_MODE": "full_duplex",
    }
    assert (BACKEND_DIR / "app" / "main.py").exists()


def test_zoom_settings_lists_both_cables(capsys) -> None:
    assert main(["zoom-settings"]) == 0
    out = capsys.readouterr().out
    assert "Speaker:     BlackHole 2ch" in out
    assert "Microphone:  BlackHole 16ch" in out
