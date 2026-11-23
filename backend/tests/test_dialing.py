import pytest
from fastapi.testclient import TestClient

from app.calling import zoom_dial
from app.calling.phone_number import BadNumber, to_international
from app.config import Settings
from app.main import create_app


@pytest.mark.parametrize(
    ("raw", "intl"),
    [
        ("090-0000-0000", "+819000000000"),
        ("03 6435 0195", "+81364350195"),
        ("+61 433 000 000", "+61433000000"),
    ],
)
def test_to_international(raw: str, intl: str) -> None:
    assert to_international(raw) == intl


@pytest.mark.parametrize("bad", ["0037-633-13678", "0120-123-456", "abc", "12"])
def test_rejects_unreachable_or_invalid(bad: str) -> None:
    with pytest.raises(BadNumber):
        to_international(bad)


@pytest.fixture(autouse=True)
def never_really_dial(monkeypatch: pytest.MonkeyPatch) -> list:
    """Safety net: no test may ever open a real zoomphonecall:// link."""
    opened: list = []
    monkeypatch.setattr(zoom_dial.subprocess, "run", lambda cmd, check: opened.append(cmd))
    return opened


def test_dial_endpoint_opens_zoom(never_really_dial: list) -> None:
    opened = never_really_dial
    client = TestClient(create_app(Settings(_env_file=None)))
    assert client.post("/calls/dial", json={"number": "090-0000-0000"}).json() == {
        "status": "dialing",
        "number": "+819000000000",
    }
    assert opened == [["open", "zoomphonecall://+819000000000"]]
    assert client.post("/calls/dial", json={"number": "0037-633-13678"}).status_code == 422
