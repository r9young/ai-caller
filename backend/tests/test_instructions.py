"""Step 5: the questions and the AI's instructions."""

from app.agent.instructions import CLOSING, build_instructions
from app.agent.opening import opening_line, property_introduction
from app.agent.questions import QUESTIONS, Property
from app.booklet.booklet import Booklet

PROP = Property("シティハウス東京新橋", "712")


def test_questions_match_report_fields() -> None:
    assert [q.key for q in QUESTIONS] == ["availability", "applications", "foreign_applicants"]


def test_property_is_spoken_naturally() -> None:
    assert PROP.spoken() == "シティハウス東京新橋の712号室"
    assert Property("ハイツ", "301号室").spoken() == "ハイツの301号室"
    assert Property("ハイツ").spoken() == "ハイツ"


def test_opening_asks_for_time_before_identifying_the_property() -> None:
    booklet = Booklet(client_name="橋本")
    opening = opening_line(booklet.client_name)
    assert opening == (
        "アキと申します。橋本のお部屋探しをお手伝いしております。"
        "今、少しお時間よろしいでしょうか。"
    )
    script = build_instructions(PROP, booklet).split("# The call")[1]
    intro = property_introduction(PROP)
    assert script.index(opening) < script.index(intro) < script.index(QUESTIONS[0].ja)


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
        "Give them the floor",
        "Answer the question they actually finish asking",
        "stop speaking right away",
        "ではないです",
    ]:
        assert must in text, must


def test_instructions_ask_for_a_slow_pace() -> None:
    assert "Speak slowly, calmly and clearly" in build_instructions(PROP)


def test_profile_pacing_applies_to_a_natural_turn_and_a_quiet_followup() -> None:
    import asyncio
    from unittest.mock import AsyncMock, Mock

    from app.agent.answer_wait import CallSignals
    from app.agent.booklet_rules import TENANT_INTRODUCTION
    from app.agent.call_router import CallRouter
    from app.agent.quiet_followup import QuietFollowup

    live = AsyncMock()
    quiet = QuietFollowup(live, CallSignals(), CallRouter(), Mock())
    asyncio.run(quiet.say("offer_profile"))
    cue = live.say.await_args.args[0]
    assert TENANT_INTRODUCTION in build_instructions(PROP) and TENANT_INTRODUCTION in cue
    assert "without asking for a reply between facts" in cue
    assert "stop and listen" in cue and "wait for their reply" in cue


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


def test_property_introduction_mentions_suumo_for_suumo_listings() -> None:
    from app.listings.listing import Listing

    prop = Property.from_listing(Listing(code="1", name="ハイツ", room="305"))
    assert "SUUMOに掲載されているハイツの305号室" in property_introduction(prop)


def test_missing_room_number_still_supplies_area_and_rent_for_agent_questions() -> None:
    from app.listings.listing import Listing

    listing = Listing(name="ハイツ", floor="10階", size_m2=20.92, rent_yen=116000)
    text = build_instructions(Property.from_listing(listing))
    assert "- 部屋番号:" not in text
    assert "- 専有面積: 20.92㎡" in text and "- 賃料: 11.6万円" in text
    assert "give any known parts first" in text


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
    assert text.count("メモして、後ほどお答えします。ほかにご質問はありますか。") == 1
    assert "say NOTHING more" in text
