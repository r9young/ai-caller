"""Download one SUUMO listing page, only when the operator pastes a link.

Never crawls: one request per paste, with a timeout and a size cap.
"""

import urllib.error
import urllib.request

from app.listings.suumo_url import NotASuumoListing, agency_code, normalise

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15"
MAX_BYTES = 3_000_000
TIMEOUT_S = 15


class FetchError(RuntimeError):
    pass


def fetch(url: str) -> tuple[str, str]:
    """Returns (normalised url, page html)."""
    clean = normalise(url)
    request = urllib.request.Request(clean, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            try:
                final = normalise(response.geturl())
            except NotASuumoListing as exc:
                raise FetchError(
                    "SUUMO redirected this link away from the individual listing."
                ) from exc
            if final.split("?")[0] != clean.split("?")[0] and not (
                agency_code(clean) and agency_code(final) == agency_code(clean)
            ):
                raise FetchError("SUUMO redirected this link to a different listing.")
            body = response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise FetchError("This listing no longer exists on SUUMO.") from e
        raise FetchError(f"SUUMO returned HTTP {e.code}.") from e
    except (urllib.error.URLError, TimeoutError) as e:
        raise FetchError(f"Could not reach SUUMO: {e}") from e
    if len(body) > MAX_BYTES:
        raise FetchError("The page is unexpectedly large; not a normal listing.")
    return clean, body.decode("utf-8", errors="replace")
