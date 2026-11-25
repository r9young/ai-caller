"""Live status during the call: provisional answers, throttled, never disturbing the call."""

import asyncio
from types import SimpleNamespace as NS

from app.agent import status_loop
from app.extraction.status_preview import StatusPreview, preview
from app.transcript.transcript_log import TranscriptLog, Turn


def answer(value: str, quote: str | None) -> dict:
    return {"value": value, "source": "stated", "quote": quote, "confidence": "high", "note": ""}


DATA = {
    "availability": answer("available", "まだ募集中です"),
    "applications": answer("not_asked", None),
    "foreign_applicants": answer("not_asked", None),
    "quiet_action": "wait",
    "permission_quote": None,
}


def test_preview_uses_the_same_rules_and_quote_check() -> None:
    calls = []

    def parse(**kw):
        calls.append(kw)
        return NS(output_parsed=StatusPreview.model_validate(DATA))

    turns = [Turn("agent", "はい、まだ募集中です", 1.0, "")]
    s = preview(turns, "ハイツ", NS(responses=NS(parse=parse)), "gpt-x")
    assert s.availability.value == "available" and s.availability.confidence == "high"
    assert "STILL IN PROGRESS" in calls[0]["instructions"]


def test_loop_updates_only_when_the_agent_said_something_new(monkeypatch) -> None:
    runs, sent = [], []
    monkeypatch.setattr(status_loop, "CHECK_EVERY_S", 0.01)
    monkeypatch.setattr(status_loop, "MIN_GAP_S", 0.0)
    monkeypatch.setattr(
        status_loop, "preview", lambda *a: runs.append(1) or StatusPreview.model_validate(DATA)
    )
    log = TranscriptLog()

    async def emit(m: dict) -> None:
        sent.append(m)

    async def run() -> None:
        task = asyncio.create_task(
            status_loop.live_status(log, emit, "ハイツ", "gpt-x", lambda: None)
        )
        await asyncio.sleep(0.1)  # nothing said yet -> no update
        log.add("agent", "まだ募集中です")
        await asyncio.sleep(0.1)  # one update
        task.cancel()

    asyncio.run(run())
    assert len(runs) == 1 and sent[0]["type"] == "status"
    assert (
        sent[0]["status"]["availability"]["value"] == "available"
        and sent[0]["status"]["updated_at"]
    )


def test_quiet_action_needs_an_agent_quote_after_the_opening() -> None:
    request = DATA | {"quiet_action": "offer_profile", "permission_quote": "どうぞ"}
    client = NS(responses=NS(parse=lambda **_: NS(output_parsed=StatusPreview(**request))))
    turns = [
        Turn("agent", "どうぞ", 0, ""),  # a pickup greeting
        Turn("ai", "お時間よろしいでしょうか", 2, ""),
        Turn("operator", "どうぞ", 4, ""),
    ]
    assert preview(turns, "ハイツ", client, "test").quiet_action == "wait"
    turns.append(Turn("agent", "はい、どうぞ。", 6, ""))
    assert preview(turns, "ハイツ", client, "test").quiet_action == "offer_profile"


def test_quiet_review_must_still_be_current_and_each_cue_needs_new_agency_speech(
    monkeypatch,
) -> None:
    from contextlib import suppress
    from unittest.mock import AsyncMock, Mock

    from app.agent import quiet_followup
    from app.agent.answer_wait import CallSignals
    from app.agent.call_router import CallRouter

    monkeypatch.setattr(status_loop, "CHECK_EVERY_S", 0.001)
    monkeypatch.setattr(status_loop, "MIN_GAP_S", 0)
    monkeypatch.setattr(quiet_followup, "QUIET_S", 0)
    log = TranscriptLog()
    log.add("ai", "お時間よろしいでしょうか。")
    log.add("agent", "はい、どうぞ。")
    log.add("ai", "サンプルハイツについてです。")
    reviews = iter(["offer_profile", "arrange_line", "ask_email", "wait"])
    seen = []
    live, router, speaker = NS(say=AsyncMock()), CallRouter(), Mock()
    speaker.is_active.return_value = True
    quiet = quiet_followup.QuietFollowup(live, CallSignals(), router, speaker)
    monkeypatch.setattr(
        status_loop, "preview", lambda *a: StatusPreview(**(DATA | {"quiet_action": next(reviews)}))
    )

    async def emit(message):
        seen.append(message)
        assert "quiet_action" not in message["status"]

    async def until(check):
        async with asyncio.timeout(2):
            while not check():
                await asyncio.sleep(0.002)

    async def run():
        task = asyncio.create_task(status_loop.live_status(log, emit, "ハイツ", "x", object, quiet))
        try:
            await until(lambda: len(seen) == 1)
            live.say.assert_not_awaited()  # queued playback keeps the first offer pending
            log.add("agent", "メールよりLINEが便利です。")
            speaker.is_active.return_value = False
            await until(lambda: live.say.await_count == 1)
            assert "add-friend link" in live.say.await_args.args[0]  # stale email offer discarded
            await asyncio.sleep(0.02)
            live.say.assert_awaited_once()  # continuing silence alone cannot repeat the cue
            router.paused = True
            log.add("agent", "メールにしてください。")
            await until(lambda: len(seen) == 3)
            router.paused = False
            await asyncio.sleep(0.02)
            live.say.assert_awaited_once()  # handback needs new public agency speech
            log.add("agent", "少々お待ちください。")
            await until(lambda: len(seen) == 4)
            await asyncio.sleep(0.02)
            live.say.assert_awaited_once()
            assert len(seen) == 4  # a current wait verdict stays cached
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    asyncio.run(run())


def test_failed_review_can_recover_during_the_same_pause(monkeypatch) -> None:
    from contextlib import suppress
    from unittest.mock import AsyncMock, Mock

    from app.agent import quiet_followup
    from app.agent.answer_wait import CallSignals
    from app.agent.call_router import CallRouter

    monkeypatch.setattr(status_loop, "CHECK_EVERY_S", 0.001)
    monkeypatch.setattr(status_loop, "MIN_GAP_S", 0.005)
    monkeypatch.setattr(quiet_followup, "QUIET_S", 0)
    review = Mock(
        side_effect=[OSError("offline"), StatusPreview(**(DATA | {"quiet_action": "ask_email"}))]
    )
    monkeypatch.setattr(status_loop, "preview", review)
    log = TranscriptLog()
    log.add("ai", "お時間よろしいでしょうか。")
    log.add("agent", "はい。メールでお願いします。")
    live = NS(say=AsyncMock())
    quiet = quiet_followup.QuietFollowup(
        live, CallSignals(), CallRouter(), NS(is_active=lambda **_: False)
    )

    async def run():
        task = asyncio.create_task(
            status_loop.live_status(log, AsyncMock(), "ハイツ", "x", object, quiet)
        )
        try:
            async with asyncio.timeout(2):
                while not live.say.await_count:
                    await asyncio.sleep(0.002)
            assert "destination email address" in live.say.await_args.args[0]
            assert review.call_count == 2
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    asyncio.run(run())


def test_prepares_after_property_introduction_but_waits_for_full_pause(monkeypatch) -> None:
    from contextlib import suppress
    from unittest.mock import AsyncMock, Mock

    from app.agent.call_router import CallRouter

    monkeypatch.setattr(status_loop, "CHECK_EVERY_S", 0.001)
    monkeypatch.setattr(status_loop, "MIN_GAP_S", 60)
    responses = [
        StatusPreview(**DATA),
        StatusPreview(**(DATA | {"quiet_action": "offer_profile", "permission_quote": "どうぞ"})),
    ]
    review = Mock(side_effect=responses)
    monkeypatch.setattr(status_loop, "preview", review)
    full_pause = asyncio.Event()
    quiet = NS(
        router=CallRouter(),
        ready=lambda *, preparing=False: preparing or full_pause.is_set(),
        say=AsyncMock(),
    )
    log = TranscriptLog()
    log.add("ai", "お時間よろしいでしょうか。")
    log.add("agent", "どうぞ。")
    statuses = asyncio.Queue()

    async def run() -> None:
        task = asyncio.create_task(
            status_loop.live_status(log, statuses.put, "ハイツ", "x", object, quiet)
        )
        try:
            async with asyncio.timeout(2):
                await statuses.get()
                log.add("ai", "ハイツについてです。まだ募集中でしょうか。")
                await statuses.get()  # new review during the normal 60-second throttle
                quiet.say.assert_not_awaited()
                full_pause.set()
                while not quiet.say.await_count:
                    await asyncio.sleep(0.001)
            quiet.say.assert_awaited_once_with("offer_profile")
            assert review.call_count == 2
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    asyncio.run(run())


def test_each_side_needs_time_to_finish_before_a_cue() -> None:
    from unittest.mock import Mock

    from app.agent.answer_wait import CallSignals
    from app.agent.call_router import CallRouter
    from app.agent.quiet_followup import QuietFollowup

    signals, router = CallSignals(), CallRouter()
    speaker = Mock()
    speaker.is_active.return_value = False
    quiet = QuietFollowup(Mock(), signals, router, speaker)
    assert not quiet.ready()  # a new call / recent AI voice
    signals.last_ai_voice = 0
    assert quiet.ready()
    router.heard("agent", 0.1)
    assert not quiet.ready()  # incoming speech, even before an agent transcript
    router.last_agent_voice = 0
    signals.agent_text("少々")
    assert not quiet.ready()  # delayed transcription
    signals.last_agent_text = 0
    speaker.is_active.return_value = True
    assert not quiet.ready()  # model finished streaming, audio is still playing
