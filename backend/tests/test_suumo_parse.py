"""Reading a SUUMO listing page (hand-made sample with SUUMO's structure)."""

from pathlib import Path

import pytest

from app.listings.page_fields import square_metres, yen
from app.listings.suumo_parse import parse
from app.listings.suumo_url import NotASuumoListing, normalise

SAMPLE = (Path(__file__).parent / "fixtures" / "suumo_listing.html").read_text(encoding="utf-8")


def test_reads_all_fields() -> None:
    listing = parse(SAMPLE, "https://suumo.jp/chintai/jnc_1/")
    assert (listing.name, listing.room, listing.layout) == ("テストハイツ渋谷", "305", "1LDK")
    assert (listing.size_m2, listing.rent_yen, listing.management_fee_yen) == (40.5, 125000, 8000)
    assert listing.floor == "3階/10階建"
    assert listing.address == "東京都渋谷区神南１"
    assert listing.stations == ["ＪＲ山手線/渋谷駅 歩5分", "東京メトロ銀座線/渋谷駅 歩7分"]
    assert listing.code == "100000000001"
    assert listing.agency.name == "(株)テスト不動産 渋谷店"
    assert listing.agency.phone == "03-1234-5678"
    assert listing.missing() == []


def test_missing_fields_are_reported() -> None:
    listing = parse("<html><h1 class='section_h1-header-title'>ハイツ</h1></html>")
    assert listing.missing() == ["agency phone"]  # room is optional (whole buildings)


@pytest.mark.parametrize(("raw", "value"), [("17.4万円", 174000), ("15000円", 15000), ("-", None)])
def test_yen(raw: str, value: int | None) -> None:
    assert yen(raw) == value


def test_square_metres() -> None:
    assert square_metres("30.21m2") == 30.21


def test_url_normalise() -> None:
    url = "https://suumo.jp/chintai/jnc_000109617432/?bc=100525511472"
    assert normalise(url) == url
    for bad in [
        "https://www.homes.co.jp/chintai/b-123/",
        "https://suumo.jp/chintai/tokyo/",
        "ftp://suumo.jp/chintai/jnc_1/",
    ]:
        with pytest.raises(NotASuumoListing):
            normalise(bad)
