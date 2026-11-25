"""Generic helpers for reading listing pages: label/value tables, yen, m²."""

import re
import unicodedata

from bs4 import Tag


def text(node: Tag | None) -> str:
    """Visible text with whitespace collapsed (<br> becomes nothing: 'SUUMO<br>物件コード')."""
    if node is None:
        return ""
    return re.sub(r"\s+", " ", node.get_text("", strip=True)).strip()


def table_pairs(soup: Tag, selector: str) -> dict[str, Tag]:
    """{label: value cell} for every <th>/<td> pair in the matching tables."""
    pairs: dict[str, Tag] = {}
    for table in soup.select(selector):
        for th in table.find_all("th"):
            td = th.find_next_sibling("td")
            if td is not None:
                pairs.setdefault(text(th), td)
    return pairs


def yen(value: str) -> int | None:
    """'17.4万円' -> 174000, '15000円' -> 15000, '-' -> None."""
    value = unicodedata.normalize("NFKC", value).replace(",", "")
    if m := re.search(r"([\d.]+)\s*万円", value):
        return round(float(m.group(1)) * 10_000)
    if m := re.search(r"(\d+)\s*円", value):
        return int(m.group(1))
    return None


def square_metres(value: str) -> float | None:
    """'30.21m2' -> 30.21."""
    m = re.search(r"([\d.]+)\s*m", unicodedata.normalize("NFKC", value))
    return float(m.group(1)) if m else None
