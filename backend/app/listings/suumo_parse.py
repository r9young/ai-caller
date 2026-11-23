"""Read a SUUMO rental listing page into a Listing.

Labels and CSS classes this relies on (checked 2026-11): the h1 title
'<name> <room>号室', the rent emphasis, the property_view_table (所在地, 駅徒歩, 間取り,
専有面積, 築年数, 建物種別), the 物件概要 table (階建, SUUMO物件コード, 情報更新日), and
the agency block after 'この物件を取り扱う店舗'. If SUUMO changes them, tests fail.
"""

import re
from datetime import datetime

from bs4 import BeautifulSoup

from app.listings.listing import Agency, Listing
from app.listings.page_fields import square_metres, table_pairs, text, yen

_TITLE = re.compile(r"^(?P<name>.+?)\s+(?P<room>[^\s]+?)号室$")


def _name_and_room(soup: BeautifulSoup) -> tuple[str, str]:
    title = text(soup.select_one("h1.section_h1-header-title"))
    m = _TITLE.match(title)
    return (m["name"], m["room"]) if m else (title, "")


def _agency(soup: BeautifulSoup) -> Agency:
    heading = next((h for h in soup.find_all("h2") if "この物件を取り扱う店舗" in text(h)), None)
    shop = heading.find_next("div", class_="itemcassette") if heading else None
    if shop is None:
        return Agency()
    return Agency(
        name=text(shop.select_one(".itemcassette-header-ttl")),
        phone=text(shop.select_one(".itemcassette_matrix-strong")),
        address=text(shop.select_one(".itemcassette_matrix-cell01")),
    )


def parse(html: str, url: str = "") -> Listing:
    soup = BeautifulSoup(html, "html.parser")
    name, room = _name_and_room(soup)
    top = table_pairs(soup, "table.property_view_table")
    outline = table_pairs(soup, "table.table_gaiyou")
    get = lambda pairs, label: text(pairs.get(label))  # noqa: E731
    fee = next(
        (text(s) for s in soup.select(".property_view_note-list span") if "管理費" in text(s)), ""
    )
    stations = top.get("駅徒歩")
    return Listing(
        url=url,
        code=get(outline, "SUUMO物件コード"),
        name=name,
        room=room,
        floor=get(outline, "階建") or get(top, "階"),
        layout=get(top, "間取り"),
        size_m2=square_metres(get(top, "専有面積")),
        rent_yen=yen(text(soup.select_one(".property_view_note-emphasis"))),
        management_fee_yen=yen(fee),
        address=get(top, "所在地"),
        stations=[text(d) for d in stations.select(".property_view_table-read")]
        if stations
        else [],
        building_type=get(top, "建物種別"),
        built=get(top, "築年数"),
        agency=_agency(soup),
        updated_on=get(outline, "情報更新日"),
        fetched_at=datetime.now().astimezone(),
    )
