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


def test_opening_is_confident_and_asks_question_1() -> None:
    assert build_opening(PROP) == (
        "お忙しいところ失礼いたします。AIアシスタントです。"
        "賃貸物件の件でお電話いたしました。物件は、シティハウス東京新橋の712号室です。"
        "聞き取りにくいところがございましたら、いつでもお気軽におっしゃってください。"
        "こちらの物件は、まだ募集中でしょうか。"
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


def test_listing_facts_are_in_the_instructions() -> None:
    from app.listings.listing import Agency, Listing

    listing = Listing(
        code="1",
        name="ハイツ",
        room="305",
        layout="1LDK",
        rent_yen=125000,
        agency=Agency(name="テスト不動産", phone="03-1234-5678"),
    )
    text = build_instructions(Property.from_listing(listing))
    for must in ["# Property facts", "間取り: 1LDK", "賃料: 12.5万円", "SUUMOで拝見しました"]:
        assert must in text, must
    assert "03-1234-5678" not in text  # the AI doesn't need the agency's number


def test_opening_mentions_suumo_for_suumo_listings() -> None:
    from app.listings.listing import Listing

    prop = Property.from_listing(Listing(code="1", name="ハイツ", room="305"))
    assert "物件は、SUUMOに掲載されている、ハイツの305号室です。" in build_opening(prop)


def test_clarity_rules() -> None:
    assert "もう一度" in build_instructions(PROP)


def test_message_taking_and_ending_rules() -> None:
    from app.booklet.booklet import Booklet

    text = build_instructions(PROP, Booklet(client_name="橋本"))
    assert "wants to GIVE you something" in text
    assert "橋本に申し伝えます" in text
    assert "最後に一点だけ" in text


def test_unclear_questions_are_deferred_and_closing_ends() -> None:
    from app.booklet.booklet import Booklet

    text = build_instructions(PROP, Booklet(client_name="橋本"))
    assert "ask to repeat ONCE" in text
    assert "橋本から改めてお電話でご回答いたします" in text
    assert "say NOTHING more" in text
