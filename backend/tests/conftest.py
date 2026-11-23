"""Shared test setup."""

import pytest

from app.calling import zoom_dial


@pytest.fixture(autouse=True)
def _never_dial_for_real(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test may ever open a real zoomphonecall:// link (it would place a real call)."""

    def refuse(cmd, check=True):
        raise AssertionError(f"A test tried to really run: {cmd}")

    monkeypatch.setattr(zoom_dial.subprocess, "run", refuse)
