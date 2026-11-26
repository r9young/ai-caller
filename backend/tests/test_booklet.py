"""The answer booklet: share levels, loading, and what reaches the AI."""

from pathlib import Path

import pytest

from app.agent.instructions import build_instructions
from app.agent.opening import opening_line
from app.agent.questions import Property
from app.booklet.booklet import Booklet, BookletItem
from app.booklet.booklet_store import BookletError, load_booklet

EXAMPLE = Path(__file__).parent.parent / "booklet.example.yaml"
PROP = Property("ハイツ", "305")


def test_share_levels_control_what_the_ai_may_say() -> None:
    b = Booklet(
        items=[
            BookletItem(topic="職業", answer="会社員です"),
            BookletItem(
                topic="年収", answer="年収600万円", share="general", general="安定収入あり"
            ),
            BookletItem(topic="現住所", answer="東京都〇〇区1-2-3", share="never"),
        ]
    )
    assert b.for_ai() == [("職業", "会社員です"), ("年収", "安定収入あり")]


def test_general_needs_its_text() -> None:
    with pytest.raises(ValueError, match="general"):
        BookletItem(topic="年収", answer="600万円", share="general")


def test_example_file_loads(tmp_path: Path) -> None:
    booklet = load_booklet(EXAMPLE)
    assert len(booklet.items) > 5
    assert load_booklet(tmp_path / "missing.yaml") == Booklet()  # no file yet -> empty


def test_broken_file_gives_a_clear_error(tmp_path: Path) -> None:
    bad = tmp_path / "booklet.yaml"
    bad.write_text("items:\n  - topic: 年収\n    answer: x\n    share: general\n", encoding="utf-8")
    with pytest.raises(BookletError, match=r"booklet\.yaml"):
        load_booklet(bad)


def test_instructions_include_only_shareable_answers() -> None:
    text = build_instructions(PROP, load_booklet(EXAMPLE))
    assert "職業 (occupation): 会社員（IT関係、正社員）です" in text
    assert "安定した収入があります" in text
    assert "年収600万円" not in text  # general item: full answer withheld
    assert "1-2-3" not in text  # never item: not sent to the AI
    assert "担当の者から改めてお電話でご連絡いたします。" in text  # example: no client name


def test_opening_names_the_caller_and_uses_the_booklet_client_if_set() -> None:
    for name, who in [("", "ご依頼主"), ("山田", "山田")]:
        line = opening_line(name)
        assert line.startswith(f"アキと申します。{who}のお部屋探しをお手伝いしております。")
        assert line in build_instructions(PROP, Booklet(client_name=name))


def test_follow_up_names_the_client_without_sama() -> None:
    from app.agent.booklet_rules import follow_up

    line = follow_up(Booklet(client_name="橋本"))
    assert "橋本に申し伝えます" in line and "橋本から改めてお電話" in line
    assert "様" not in line


def test_viewing_is_always_yes() -> None:
    text = build_instructions(PROP, Booklet(client_name="橋本"))
    assert "ALWAYS answer yes" in text
    assert "はい、ぜひ内見させていただきたいです。" in text
