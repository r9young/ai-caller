"""Listings API + store, with the network fetch replaced by the sample page."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api import routes_listings
from app.config import Settings
from app.listings import suumo_fetch
from app.main import create_app

SAMPLE = (Path(__file__).parent / "fixtures" / "suumo_listing.html").read_text(encoding="utf-8")
URL = "https://suumo.jp/chintai/jnc_1/"


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(routes_listings, "fetch", lambda url: (URL, SAMPLE))
    return TestClient(create_app(Settings(_env_file=None, listings_dir=tmp_path)))


def test_read_then_save_then_list(client: TestClient) -> None:
    read = client.post("/listings/read", json={"url": URL}).json()
    assert read["missing"] == []
    listing = read["listing"]
    listing["room"] = "306"  # operator corrects a field before saving
    assert client.post("/listings", json=listing).status_code == 200
    saved = client.get("/listings/100000000001").json()
    assert saved["room"] == "306"
    assert [x["code"] for x in client.get("/listings").json()] == ["100000000001"]


def test_rejects_non_suumo_links(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(routes_listings, "fetch", suumo_fetch.fetch)  # real URL check, no network
    response = client.post("/listings/read", json={"url": "https://www.homes.co.jp/chintai/b-1/"})
    assert response.status_code == 400
    assert "SUUMO" in response.json()["detail"]


def test_cannot_save_without_phone(client: TestClient) -> None:
    listing = client.post("/listings/read", json={"url": URL}).json()["listing"]
    listing["agency"]["phone"] = ""
    assert client.post("/listings", json=listing).status_code == 422


def test_bad_code_is_rejected(client: TestClient) -> None:
    assert client.get("/listings/..%2Fsecret").status_code in (404, 422)
