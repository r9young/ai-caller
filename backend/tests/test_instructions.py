"""Step 5: the questions and the AI's instructions."""

from app.agent.instructions import CLOSING, build_instructions, build_opening
from app.agent.questions import QUESTIONS, Property

PROP = Property("シティハウス東京新橋", "712")


def test_questions_match_report_fields() -> None:
    assert [q.key for q in QUESTIONS] == ["availability", "applications", "foreign_applicants"]


def test_property_is_spoken_naturally() -> None:
    assert PROP.spoken() == "シティハウス東京新橋の712号室"
    assert Property("ハイツ", "301号室").spoken() == "ハイツの301号室"
    assert Property("ハイツ").spoken() == "ハイツ"


def test_opening_names_the_property() -> None:
    assert build_opening(PROP) == (
        "お忙しいところ失礼いたします。AIアシスタントです。"
        "シティハウス東京新橋の712号室の空室状況についてお伺いしてもよろしいでしょうか。"
    )


def test_instructions_list_questions_in_order() -> None:
    text = build_instructions(PROP)
    positions = [text.index(q.ja) for q in QUESTIONS]
    assert positions == sorted(positions)


def test_instructions_contain_the_key_rules() -> None:
    text = build_instructions(PROP)
    for must in [
        "シティハウス東京新橋の712号室",
        CLOSING,
        "Never guess",
        "確認します",
        "Do not ask about rent",
        "AI assistant",
        "one per turn",
    ]:
        assert must in text, must


def test_instructions_include_turn_taking_rules() -> None:
    text = build_instructions(PROP)
    for must in [
        "Keep listening while they pause",
        "Backchannel policy",
        "stop speaking right away",
        "ではないです",
    ]:
        assert must in text, must


def test_instructions_ask_for_a_slow_pace() -> None:
    assert "Speak slowly, calmly and clearly" in build_instructions(PROP)
