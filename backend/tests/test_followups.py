"""Open questions after a call: list, add answers to the booklet, mark as done."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.booklet.booklet_store import load_booklet
from app.booklet.booklet_writer import add_item
from app.config import Settings
from app.main import create_app

CALL = "2026-11-23_1828_ハイツ"


def test_add_item_keeps_comments_and_quotes_safely(tmp_path: Path) -> None:
    path = tmp_path / "booklet.yaml"
    path.write_text(
        "# my notes\nclient_name: 橋本\nitems:\n"
        "  - topic: 国籍\n    answer: オーストラリア国籍です\n",
        encoding="utf-8",
    )
    booklet = add_item(path, "年齢", '42歳です: "really"')
    assert path.read_text(encoding="utf-8").startswith("# my notes")
    assert [i.topic for i in booklet.items] == ["国籍", "年齢"]
    assert booklet.items[1].answer == '42歳です: "really"'


@pytest.fixture
def setup(tmp_path: Path):
    sessions = tmp_path / "sessions"
    folder = sessions / CALL
    folder.mkdir(parents=True)
    meta = {
        "property": "ハイツ",
        "listing": {"agency": {"name": "テスト不動産", "phone": "03-1234-5678"}},
    }
    (folder / "meta.json").write_text(json.dumps(meta))
    questions = [
        {"at": "01:05", "question": "何歳ですか", "ai_reply": "…", "needs_follow_up": True},
        {
            "at": "02:00",
            "question": "お仕事は？",
            "ai_reply": "会社員です",
            "needs_follow_up": False,
        },
        {"at": "03:10", "question": "ペットは？", "ai_reply": "…", "needs_follow_up": True},
    ]
    (folder / "report.json").write_text(json.dumps({"agent_questions": questions}))
    booklet = tmp_path / "booklet.yaml"
    booklet.write_text("items:\n", encoding="utf-8")
    client = TestClient(
        create_app(Settings(_env_file=None, sessions_dir=sessions, booklet_path=booklet))
    )
    return client, booklet


def test_open_questions_and_resolving(setup) -> None:
    client, booklet = setup
    f = client.get(f"/sessions/{CALL}/followups").json()
    assert [q["question"] for q in f["open"]] == ["何歳ですか", "ペットは？"]
    assert f["agency_phone"] == "03-1234-5678"
    assert client.get("/sessions").json()[0]["open_questions"] == 2

    r = client.post(
        f"/sessions/{CALL}/followups/0",
        json={"how": "booklet", "topic": "年齢", "answer": "42歳です"},
    )
    assert r.status_code == 200
    assert [(i.topic, i.answer) for i in load_booklet(booklet).items] == [("年齢", "42歳です")]
    client.post(f"/sessions/{CALL}/followups/2", json={"how": "called"})
    assert client.get(f"/sessions/{CALL}/followups").json()["open"] == []
    assert client.get("/sessions").json()[0]["open_questions"] == 0


def test_booklet_answer_needs_topic_and_answer(setup) -> None:
    client, _ = setup
    r = client.post(
        f"/sessions/{CALL}/followups/0", json={"how": "booklet", "topic": "", "answer": ""}
    )
    assert r.status_code == 422
