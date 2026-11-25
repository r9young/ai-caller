"""The same building can have different units, advertisers and published terms."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.agent.property_facts import build_property_facts
from app.api import routes_listings
from app.api.call_start import StartRequest, _property
from app.config import Settings
from app.listings import ai_reader
from app.listings.listing import Listing, PageNote
from app.listings.suumo_url import normalise
from app.main import create_app

HTML = (Path(__file__).parent / "fixtures/suumo_agency_listing.html").read_text()
URL = "https://suumo.jp/chintai/bc_100000000002/"


def test_screenshot_listing_from_read_to_saved_call(tmp_path, monkeypatch):
    settings = Settings(_env_file=None, listings_dir=tmp_path, openai_api_key="test")
    client = TestClient(create_app(settings))
    monkeypatch.setattr(routes_listings, "fetch", lambda url: (normalise(url), HTML))
    good = PageNote(topic="入居条件", source="POINT", quote="ペット・楽器相談可")
    bad = PageNote(topic="入居条件", source="POINT", quote="ペット無条件可")
    other = PageNote(topic="設備", source="別物件", quote="別の物件の広告")
    parse = Mock(
        return_value=SimpleNamespace(output_parsed=ai_reader.Reading(notes=[bad, other, good]))
    )
    monkeypatch.setattr(
        ai_reader, "OpenAI", lambda **_: SimpleNamespace(responses=SimpleNamespace(parse=parse))
    )
    response = client.post("/listings/read", json={"url": URL})
    assert response.status_code == 200
    data = response.json()
    listing = Listing(**data["listing"])
    assert data["ai_status"] == "read" and not data["missing"]
    assert (listing.name, listing.room) == ("パークアクシス新宿百人町", "")
    assert (listing.layout, listing.size_m2, listing.rent_yen) == ("1DK", 28.17, 172000)
    assert listing.management_fee_yen == 15000
    assert listing.costs == {"敷金": "17.2万円", "礼金": "-"}
    assert len(listing.stations) == 3 and listing.stations[-1].endswith("歩18分")
    assert listing.agency.name == "(株)ユウキ・ホーム麻布十番店"
    assert listing.agency.phone == "03-5730-0066" and "無休" in listing.agency.hours
    assert "FR1ヶ月" in listing.highlights[0] and "宅配ボックス" in listing.amenities
    assert listing.page_notes == [good]
    model_input = json.loads(parse.call_args.kwargs["input"])
    assert "別の物件" not in str(model_input)
    assert client.post("/listings", json=data["listing"]).status_code == 200
    prop = _property(settings, StartRequest(listing_code=listing.code))
    facts = build_property_facts(prop.listing)
    assert all(
        v in facts for v in ("大久保駅 歩10分", "落合駅 歩18分", "FR1ヶ月", "ペット・楽器相談可")
    )
    assert "1LDK" not in facts and "の号室" not in facts


def test_ai_failure_preserves_the_page_and_mismatch_blocks_it(tmp_path, monkeypatch):
    settings = Settings(_env_file=None, listings_dir=tmp_path, openai_api_key="test")
    client = TestClient(create_app(settings))
    monkeypatch.setattr(routes_listings, "fetch", lambda url: (url, HTML))
    monkeypatch.setattr(routes_listings, "read_notes", Mock(side_effect=ValueError("no reading")))
    got = client.post("/listings/read", json={"url": URL}).json()
    assert got["ai_status"] == "unavailable" and got["listing"]["rent_yen"] == 172000
    assert (
        client.post("/listings/read", json={"url": URL.replace("002/", "003/")}).status_code == 422
    )
    assert client.get("/listings").json() == []
