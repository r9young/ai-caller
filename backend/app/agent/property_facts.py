"""The property fact sheet the AI knows before the call, to answer 「どちらの物件ですか？」."""

from app.listings.listing import Listing


def _yen(value: int | None) -> str:
    if value is None:
        return ""
    return f"{value / 10_000:g}万円" if value >= 10_000 else f"{value}円"


def build_property_facts(listing: Listing) -> str:
    rows = [
        ("物件名", listing.name),
        ("部屋番号", f"{listing.room}号室" if listing.room else ""),
        ("階", listing.floor),
        ("間取り", listing.layout),
        ("専有面積", f"{listing.size_m2:g}㎡" if listing.size_m2 else ""),
        ("賃料", _yen(listing.rent_yen)),
        ("管理費・共益費", _yen(listing.management_fee_yen)),
        ("所在地", listing.address),
        ("最寄り駅", "、".join(listing.stations[:2])),
        ("建物", " ".join(x for x in (listing.building_type, listing.built) if x)),
        ("SUUMO物件コード", listing.code),
        ("掲載", "SUUMO"),
    ]
    facts = "\n".join(f"- {label}: {value}" for label, value in rows if value)
    return f"""\
# Property facts (from the listing; you know these before the call)
{facts}

- Use these to identify the property when the agent asks which one it is
  (例: 「SUUMOで拝見しました。{listing.name}の{listing.room}号室、{listing.layout}のお部屋です。」).
- You may confirm a detail the agent reads back (家賃、間取り、所在地). Do not recite the
  whole list, and do not bring up rent or costs yourself.
- If the agent's information differs from these facts, do not argue: note it politely
  (「掲載ではそのように拝見しましたが、承知しました」) and continue.
"""
