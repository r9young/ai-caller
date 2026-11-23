"""Accept only SUUMO rental listing links, and normalise them."""

import re
from urllib.parse import urlsplit

_PATH = re.compile(r"^/chintai/(jnc_\d+)/?$")


class NotASuumoListing(ValueError):
    pass


def normalise(url: str) -> str:
    """'https://suumo.jp/chintai/jnc_000109617432/?bc=100525511472' -> same, cleaned.

    Raises NotASuumoListing for anything else (e.g. HOME'S, whose 0037 tracking numbers
    Zoom cannot call).
    """
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or parts.hostname not in ("suumo.jp", "www.suumo.jp"):
        raise NotASuumoListing("Please paste a SUUMO rental listing link (suumo.jp/chintai/...).")
    if not _PATH.match(parts.path):
        raise NotASuumoListing("This SUUMO link is not a single rental listing (jnc_...).")
    query = f"?{parts.query}" if parts.query else ""
    return f"https://suumo.jp{parts.path.rstrip('/')}/{query}"
