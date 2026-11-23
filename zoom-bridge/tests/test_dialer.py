import pytest

from bridge.dialer import dial, to_international, zoom_link


@pytest.mark.parametrize(
    ("raw", "intl"),
    [
        ("03-1234-5678", "+81312345678"),
        ("090 1234 5678", "+819012345678"),
        ("+61 426 000 000", "+61426000000"),
    ],
)
def test_to_international(raw: str, intl: str) -> None:
    assert to_international(raw) == intl


@pytest.mark.parametrize("bad", ["", "12", "03-1234-abcd", "0312345678; rm -rf /"])
def test_rejects_bad_numbers(bad: str) -> None:
    with pytest.raises(ValueError):
        to_international(bad)


def test_dial_opens_zoom_link() -> None:
    opened = []
    link = dial("03-1234-5678", run=lambda cmd, check: opened.append(cmd))
    assert link == zoom_link("03-1234-5678") == "zoomphonecall://+81312345678"
    assert opened == [["open", "zoomphonecall://+81312345678"]]
