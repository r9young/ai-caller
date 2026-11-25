import pytest

from bridge.dialer import dial, normalize


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("03-1234-5678", "0312345678"),
        ("090 1234 5678", "09012345678"),
        ("+81 (3) 1234.5678", "+81312345678"),
    ],
)
def test_normalize(raw: str, clean: str) -> None:
    assert normalize(raw) == clean


@pytest.mark.parametrize("bad", ["", "12", "03-1234-abcd", "tel:0312345678", "0312345678; rm -rf"])
def test_normalize_rejects(bad: str) -> None:
    with pytest.raises(ValueError):
        normalize(bad)


def test_dial_opens_tel_link() -> None:
    calls = []
    assert dial("03-1234-5678", run=lambda cmd, check: calls.append(cmd)) == "0312345678"
    assert calls == [["open", "tel:0312345678"]]
