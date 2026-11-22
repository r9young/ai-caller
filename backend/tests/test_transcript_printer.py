import asyncio

from commands.transcript_printer import TranscriptPrinter


def test_prints_one_line_per_speaker_turn(capsys) -> None:
    p = TranscriptPrinter()

    async def feed() -> None:
        for m in [
            {"type": "state", "state": "running", "property": "ハイツの301号室"},
            {"type": "transcript", "speaker": "ai", "text": "お忙しい"},
            {"type": "transcript", "speaker": "ai", "text": "ところ"},
            {"type": "transcript", "speaker": "agent", "text": "はい"},
            {"type": "error", "message": "oops"},
        ]:
            await p(m)

    asyncio.run(feed())
    assert capsys.readouterr().out == (
        "[running] ハイツの301号室\n\nAI   : お忙しいところ\nAgent: はい\n[error] oops\n"
    )
