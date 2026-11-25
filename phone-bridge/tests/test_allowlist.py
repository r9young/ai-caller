from pathlib import Path

import pytest

from bridge import allowlist


def test_load_skips_comments_and_normalizes(tmp_path: Path) -> None:
    f = tmp_path / "allowed.txt"
    f.write_text("# header\n\n03-3350-9761  # school\n+81 90 0000 0000\n", encoding="utf-8")
    assert allowlist.load(f) == {"0333509761", "09000000000"}


def test_load_missing_file_is_empty(tmp_path: Path) -> None:
    assert allowlist.load(tmp_path / "nope.txt") == set()


def test_load_reports_bad_line(tmp_path: Path) -> None:
    f = tmp_path / "allowed.txt"
    f.write_text("03-3350-9761\nnot a number\n", encoding="utf-8")
    with pytest.raises(ValueError, match="line 2"):
        allowlist.load(f)


def test_blocked_unless_listed_or_forced() -> None:
    allowed = {"0333509761"}
    assert allowlist.blocked_reason("0333509761", allowed) is None
    assert allowlist.blocked_reason("+81333509761", allowed) is None
    assert allowlist.blocked_reason("09012345678", allowed) is not None
    assert allowlist.blocked_reason("09012345678", allowed, force=True) is None


def test_confirmed_needs_last_four_digits() -> None:
    assert allowlist.confirmed("0333509761", " 9761 ")
    assert not allowlist.confirmed("0333509761", "y")
    assert not allowlist.confirmed("0333509761", "")
