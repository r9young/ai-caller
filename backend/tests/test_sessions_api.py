"""Past calls API (step 10): list, report, transcript, audio; no access outside sessions/."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

CALL = "2026-11-23_1430_ハイツの305号室"


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    folder = tmp_path / CALL
    folder.mkdir()
    (folder / "meta.json").write_text(
        json.dumps(
            {"property": "ハイツの305号室", "started_at": "2026-11-23T14:30:00+09:00", "turns": 2}
        )
    )
    (folder / "transcript.jsonl").write_text(
        json.dumps({"speaker": "agent", "text": "はい", "start_s": 1.0, "at": ""}) + "\n"
    )

    def value(v):
        return {
            "value": v,
            "source": "stated",
            "quote": None,
            "confidence": "high",
            "note": "",
        }

    report = {
        "availability": value("available"),
        "applications": value("none"),
        "foreign_applicants": value("unknown"),
        "summary": "OK",
        "follow_up_required": True,
    }
    (folder / "report.json").write_text(json.dumps(report))
    (folder / "audio.wav").write_bytes(b"RIFF0000WAVE")
    (tmp_path / "outside.txt").write_text("secret")
    return TestClient(create_app(Settings(_env_file=None, sessions_dir=tmp_path)))


def test_list_shows_results_at_a_glance(client: TestClient) -> None:
    [call] = client.get("/sessions").json()
    assert call["id"] == CALL and call["property"] == "ハイツの305号室"
    assert call["results"] == {
        "availability": "available",
        "applications": "none",
        "foreign_applicants": "unknown",
    }
    assert call["has_report"] and call["has_audio"] and call["follow_up_required"]


def test_report_transcript_and_audio(client: TestClient) -> None:
    assert client.get(f"/sessions/{CALL}/report").json()["summary"] == "OK"
    assert client.get(f"/sessions/{CALL}/transcript").json()[0]["text"] == "はい"
    audio = client.get(f"/sessions/{CALL}/audio")
    assert audio.status_code == 200 and audio.headers["content-type"] == "audio/wav"


@pytest.mark.parametrize("bad", ["..", "..%2Foutside.txt", "missing-call", "a.b"])
def test_no_access_outside_sessions(client: TestClient, bad: str) -> None:
    assert client.get(f"/sessions/{bad}/report").status_code == 404
