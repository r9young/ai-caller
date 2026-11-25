"""Read the selected unit and advertising agency from SUUMO's jnc and bc layouts."""

import re
from datetime import datetime

from bs4 import BeautifulSoup, Tag

from app.listings.listing import Agency, Listing
from app.listings.page_fields import square_metres, table_pairs, text, yen

_TITLE = re.compile(r"^(?P<name>.+?)\s+(?P<room>[^\s]+?)号室$")
_COSTS = (
    "敷金",
    "礼金",
    "保証金",
    "敷引・償却",
    "敷金積み増し",
    "損保",
    "保証会社",
    "ほか初期費用",
    "ほか諸費用",
)
_UNIT = ("向き", "間取り詳細", "構造", "築年月", "総戸数", "駐車場")
_TERMS = ("入居", "条件", "契約期間", "取引態様", "備考", "周辺情報")


def _agency(soup: BeautifulSoup) -> Agency:
    # jnc can list many agencies below the selected shop.
    heading = next((h for h in soup.find_all("h2") if text(h) == "この物件を取り扱う店舗"), None)
    shop = heading.find_next_sibling() if heading else None
    if shop and "itemcassette" in shop.get("class", []):
        return Agency(
            name=text(shop.select_one(".itemcassette-header-ttl")),
            phone=text(shop.select_one(".itemcassette_matrix-strong")),
            address=text(shop.select_one(".itemcassette_matrix-cell01")),
            hours=text(shop.select_one(".itemcassette_matrix-cell02")),
        )
    # bc has a contact card for the advertiser of this exact listing.
    primary = soup.select_one(".property_view")
    card = primary.select_one(".advance_actioncard_reserve") if primary else None
    if card is None:
        return Agency()
    hours = card.select_one(".advance_actioncard_reserve-sales_detail")
    return Agency(
        name=text(
            card.select_one(
                ".advance_actioncard_reserve-sales_title, .advance_actioncard_reserve-sales-title"
            )
        ),
        phone=text(
            card.select_one(
                ".advance_actioncard_reserve-item_number, .advance_actioncard_reserve-item-number"
            )
        ),
        hours=text(hours).split("お電話の際")[0].strip(),
    )


def _overview(soup: BeautifulSoup) -> dict[str, str]:
    heading = next((h for h in soup.select("h2") if text(h) == "物件概要"), None)
    section = heading.find_next_sibling() if heading else soup.select_one("table.table_gaiyou")
    if section is None:
        return {}
    return {
        text(th): " ".join(td.stripped_strings)
        for th in section.select("th")
        if (td := th.find_next_sibling("td")) is not None
    }


def _fields(top: Tag, outline: dict[str, str]) -> dict[str, str]:
    cells = table_pairs(top, "table.property_view_table")
    values = {k: " ".join(v.stripped_strings) for k, v in cells.items()} | outline
    for row in top.select(".property_data"):
        values[text(row.select_one(".property_data-title"))] = text(
            row.select_one(".property_data-body")
        )
    for span in top.select(".property_view_note-list span"):
        parts = re.split(r"[:：]", text(span), maxsplit=1)
        if len(parts) == 2:
            values[parts[0].strip()] = parts[1].strip()
    if "敷金/礼金" in values:
        parts = re.split(r"[/／]", values["敷金/礼金"], maxsplit=1)
        if len(parts) == 2:
            values["敷金"], values["礼金"] = (p.strip() for p in parts)
    return values


def parse(html: str, url: str = "") -> Listing:
    soup = BeautifulSoup(html, "html.parser")
    title = text(soup.select_one("h1.section_h1-header-title"))
    title = re.sub(r"\s+[-\uff0d]\s+.+?が提供する賃貸物件情報$", "", title)
    match = _TITLE.fullmatch(title)
    top = soup.select_one(".property_view") or soup
    outline = _overview(soup)
    fields = _fields(top, outline)
    stations = top.select(".property_view_detail--train .property_view_detail-text")
    if not stations:
        station_cell = table_pairs(top, "table.property_view_table").get("駅徒歩")
        stations = station_cell.select(".property_view_table-read") if station_cell else []
    features = [
        item.strip()
        for row in soup.select("#bkdt-option li")
        for item in re.split(r"[、,]", text(row))
        if item.strip()
    ]
    return Listing(
        url=url,
        code=fields.get("SUUMO物件コード", ""),
        name=match["name"] if match else title,
        room=match["room"] if match else "",
        floor=fields.get("階建") or fields.get("階", ""),
        layout=fields.get("間取り", ""),
        size_m2=square_metres(fields.get("専有面積", "")),
        rent_yen=yen(
            text(top.select_one(".property_view_note-emphasis, .property_view_main-emphasis"))
        ),
        management_fee_yen=yen(fields.get("管理費・共益費", "")),
        address=fields.get("所在地")
        or text(top.select_one(".property_view_detail--location .property_view_detail-text")),
        stations=[text(station) for station in stations],
        building_type=fields.get("建物種別", ""),
        built=fields.get("築年数", ""),
        agency=_agency(soup),
        updated_on=fields.get("情報更新日", ""),
        costs={k: fields[k] for k in _COSTS if fields.get(k)},
        unit_details={k: fields[k] for k in _UNIT if fields.get(k)},
        terms={k: fields[k] for k in _TERMS if fields.get(k)}
        | {
            k: v
            for k, v in outline.items()
            if k
            not in (
                *_COSTS,
                *_UNIT,
                *_TERMS,
                "階建",
                "SUUMO物件コード",
                "情報更新日",
                "携帯用QRコード",
            )
            and v
            and v != "-"
        },
        amenities=list(dict.fromkeys(features)),
        highlights=[
            text(n)
            for n in top.select(".property_view_point-title, .property_view_point-text")
            if text(n)
        ],
        fetched_at=datetime.now().astimezone(),
    )
