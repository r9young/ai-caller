"""Step 6: saving a call (folder, transcript, audio, mixdown, meta). No hardware."""

import asyncio
import json
import wave
from datetime import datetime
from pathlib import Path

from app.agent.call_recording import CallRecording
from app.agent.questions import Property
from app.storage.session_store import new_session_dir, slug
from app.transcript.transcript_log import TranscriptLog


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t


def test_folder_names_are_safe_and_unique(tmp_path: Path) -> None:
    assert slug("パークアクシス新宿百人町の204号室") == "パークアクシス新宿百人町の204号室"
    assert slug("a/b\\c:d") == "a-b-c-d"
    now = datetime(2026, 11, 23, 14, 30)
    first = new_session_dir(tmp_path, "ハイツ 305", now)
    second = new_session_dir(tmp_path, "ハイツ 305", now)
    assert first.name == "2026-11-23_1430_ハイツ-305"
    assert second.name == "2026-11-23_1430_ハイツ-305-2"


def test_transcript_joins_pieces_into_turns(tmp_path: Path) -> None:
    clock = Clock()
    log = TranscriptLog(clock)
    log.add("ai", "お忙しい")
    log.add("ai", "ところ")
    clock.t = 65.0
    log.add("agent", "はい")
    log.write(tmp_path)
    lines = [json.loads(x) for x in (tmp_path / "transcript.jsonl").read_text().splitlines()]
    assert [(x["speaker"], x["text"], x["start_s"]) for x in lines] == [
        ("ai", "お忙しいところ", 0.0),
        ("agent", "はい", 65.0),
    ]
    assert (tmp_path / "transcript.txt").read_text() == (
        "[00:00] AI: お忙しいところ\n[01:05] Agent: はい\n"
    )


def test_call_recording_saves_everything(tmp_path: Path) -> None:
    rec = CallRecording(tmp_path, Property("ハイツ", "305"), {"voice": "harema"})
    seen = []

    async def ui(message: dict) -> None:
        seen.append(message)

    async def call() -> None:
        emit = rec.wrap(ui)
        await emit({"type": "transcript", "speaker": "ai", "text": "もしもし"})
        await emit({"type": "level", "mic": 0.1, "ai": 0.0, "mic_muted": False})

    asyncio.run(call())
    rec.audio.write_agent(b"\x10\x00" * 2400)  # 0.1 s
    rec.audio.write_ai(b"\x20\x00" * 4800)  # 0.2 s
    folder = rec.close()

    assert len(seen) == 2  # the UI still gets every message
    names = {p.name for p in folder.iterdir()}
    assert names == {
        "meta.json",
        "transcript.jsonl",
        "transcript.txt",
        "agent.wav",
        "ai.wav",
        "audio.wav",
    }
    with wave.open(str(folder / "audio.wav")) as w:
        assert w.getnframes() == 4800  # as long as the longer side
        first = int.from_bytes(w.readframes(1), "little", signed=True)
        assert first == 0x10 + 0x20  # both sides mixed
    meta = json.loads((folder / "meta.json").read_text())
    assert meta["property"] == "ハイツの305号室"
    assert meta["voice"] == "harema"
    assert meta["turns"] == 1
    assert rec.close() == folder  # closing twice is safe


def test_late_speech_to_text_joins_the_right_turn() -> None:
    """Agent text arriving late, interleaved with the AI's reply, still forms clean turns."""
    clock = Clock()
    log = TranscriptLog(clock)
    for t, who, text in [
        (21.0, "agent", "はい、どう"),
        (21.1, "ai", "パーク"),
        (21.2, "agent", "ぞ"),
        (21.3, "ai", "アクシス…ですか。"),
        (31.0, "agent", "はい、募集中です"),
    ]:
        clock.t = t
        log.add(who, text)
    assert [(x.speaker, x.text) for x in log.turns] == [
        ("agent", "はい、どうぞ"),
        ("ai", "パークアクシス…ですか。"),
        ("agent", "はい、募集中です"),
    ]


def test_network_announcements_are_recognised() -> None:
    from app.agent.network_messages import is_network_message

    assert is_network_message("ご利用方法を確認の上おかけ直しください")
    assert is_network_message("おかけになった電話は、電波の届かない場所に…")
    assert not is_network_message("はい、ユウキ・ホームでございます")


def test_call_ends_after_the_closing_line(monkeypatch) -> None:
    import time as _time

    from app.agent import call_end
    from app.agent.answer_wait import CallSignals
    from app.agent.instructions import CLOSING

    signals = CallSignals()
    signals.ai_text("お忙しいところ失礼いたします。")
    signals.ai_text("ご対応いただき、ありがとうございます。送付先のアドレスを伺えますか。")
    signals.last_ai_voice = _time.monotonic() - 5
    monkeypatch.setattr(call_end, "AFTER_CLOSING_QUIET_S", 0.1)

    async def run() -> bool:
        task = asyncio.create_task(call_end.end_after_closing(signals))
        await asyncio.sleep(0.5)
        still_running = not task.done()
        signals.ai_text(CLOSING)
        await asyncio.wait_for(task, 2)
        return still_running

    assert asyncio.run(run()) is True
