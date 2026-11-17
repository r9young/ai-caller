# Plan — AI Japanese Real Estate Voice Assistant (Version 1)

**Last updated:** 2026-11-18

## Changes in this revision

- Added a **React + TypeScript frontend**. It replaces the terminal interface.
- **Python backend** for the voice AI, audio, and extraction.
- The **frontend and backend are separate projects** that talk over HTTP and a WebSocket.
- Both sides are broken into **small, single-purpose components and modules**.
- Each question now has **its own field** in the JSON report, with a fixed list of allowed values.
- Added recording of **both sides of the audio** and timestamped transcript logging.

---

## Goal

Build an application that speaks Japanese, listens through the Mac's microphone, asks follow-up questions, and produces a structured report.

For the first tests, you pretend to be a Japanese real estate agent.

## Version 1 — Local prototype

| Area | Choice |
|---|---|
| Hardware | Mac + microphone + headphones |
| Frontend | TypeScript + React (Vite) |
| Backend | Python (FastAPI) |
| Voice AI | OpenAI Realtime Agents SDK (Python) |
| Frontend ↔ backend | REST for commands, WebSocket for live events |
| Output | Transcript, audio recording, JSON report |

---

## 1. Architecture

```
┌──────────────────────────┐   REST (commands)    ┌───────────────────────────────┐
│  Frontend (React + TS)   │ ───────────────────► │  Backend (Python / FastAPI)   │
│  control panel in the    │                      │                               │
│  browser                 │ ◄─────────────────── │  - OpenAI Realtime session    │
│                          │  WebSocket (events)  │  - Mac mic in / headphones out│
└──────────────────────────┘                      │  - Recording, transcript      │
                                                  │  - JSON extraction            │
                                                  └───────────────────────────────┘
```

**Key decision: audio runs in the Python backend, not in the browser.**

- The same audio code can later be pointed at Zoom + BlackHole without rewriting it.
- The OpenAI API key never reaches the browser.
- The frontend is a pure control panel. It sends commands and shows what's happening.

### Folder structure

```
real-estate-voice-ai/
├── PLAN.md
├── CLAUDE.md
├── frontend/                # separate project (npm)
└── backend/                 # separate project (Python, uv or pip)
```

Each part can be started, tested, and changed on its own.

---

## 2. Backend (Python)

Each module does one job.

```
backend/
├── app/
│   ├── main.py                  # creates the FastAPI app and wires modules together
│   ├── config.py                # settings from .env (API key, audio devices, paths)
│   │
│   ├── api/
│   │   ├── routes_session.py    # POST /session/start, /pause, /resume, /end
│   │   ├── routes_operator.py   # POST /session/instruction
│   │   ├── routes_reports.py    # GET /sessions, GET /sessions/{id}/report
│   │   └── websocket.py         # WS /ws — pushes live events to the frontend
│   │
│   ├── audio/
│   │   ├── devices.py           # list and select input/output devices
│   │   ├── mic_input.py         # capture microphone audio
│   │   ├── speaker_output.py    # play AI audio to headphones
│   │   └── recorder.py          # save both sides (agent + AI) to WAV
│   │
│   ├── agent/
│   │   ├── questions.py         # the question list (Japanese + English)
│   │   ├── instructions.py      # builds the system prompt for the AI
│   │   └── realtime_session.py  # wraps the OpenAI Realtime session
│   │
│   ├── control/
│   │   ├── state_machine.py     # idle → running ⇄ paused → ended
│   │   └── operator_queue.py    # holds private operator instructions
│   │
│   ├── transcript/
│   │   └── transcript_log.py    # timestamped turns: ai / agent / operator
│   │
│   ├── extraction/
│   │   ├── schema.py            # Pydantic models for the JSON report
│   │   ├── extractor.py         # text model → strict JSON from the transcript
│   │   └── status_preview.py    # provisional /status during the call
│   │
│   ├── events/
│   │   └── event_bus.py         # internal publish/subscribe; feeds the WebSocket
│   │
│   └── storage/
│       └── session_store.py     # saves files to sessions/<session-id>/
│
├── cli.py                       # terminal test harness (no frontend needed)
└── tests/
```

### API

| Method | Path | Purpose |
|---|---|---|
| POST | `/session/start` | Start a call (body: property name and room) |
| POST | `/session/pause` | Pause AI responses |
| POST | `/session/resume` | Resume the conversation |
| POST | `/session/end` | Close politely, save, run extraction |
| POST | `/session/instruction` | Send a private operator instruction |
| GET | `/session/status` | Provisional information collected so far |
| GET | `/sessions` | List past sessions |
| GET | `/sessions/{id}/report` | Final JSON report |
| GET | `/sessions/{id}/audio` | Recorded audio |
| WS | `/ws` | Live events (see below) |

### WebSocket events

| Event | Payload |
|---|---|
| `state_changed` | `idle` / `running` / `paused` / `ended` |
| `transcript_turn` | speaker, text, timestamp |
| `ai_speaking` / `ai_stopped` | — |
| `agent_speaking` / `agent_stopped` | — |
| `operator_instruction_used` | instruction text |
| `status_updated` | provisional field values |
| `report_ready` | session id |
| `error` | message |

### Saved files per session

```
sessions/2026-11-18_1430_citytower712/
├── transcript.jsonl     # one line per turn, with timestamp and speaker
├── transcript.txt       # human-readable version
├── audio.wav            # both sides mixed (or agent.wav + ai.wav)
└── report.json          # final extraction
```

---

## 3. Frontend (TypeScript + React)

The frontend contains no AI logic. It only sends commands and displays events.

```
frontend/src/
├── main.tsx
├── App.tsx                        # page layout only
│
├── types/
│   ├── session.ts                 # SessionState, TranscriptTurn
│   ├── report.ts                  # matches backend schema.py
│   └── events.ts                  # WebSocket event types
│
├── api/
│   ├── httpClient.ts              # base fetch wrapper
│   ├── sessionApi.ts              # start / pause / resume / end
│   ├── operatorApi.ts             # send instruction
│   └── reportsApi.ts              # list sessions, get report
│
├── hooks/
│   ├── useEventSocket.ts          # connects to /ws, reconnects, parses events
│   ├── useSessionState.ts         # current state from events
│   ├── useTranscript.ts           # transcript turns from events
│   └── useStatusPreview.ts        # provisional field values
│
└── components/
    ├── layout/
    │   ├── Header.tsx
    │   └── ConnectionIndicator.tsx    # backend connected / disconnected
    │
    ├── session/
    │   ├── PropertyForm.tsx           # property name + room number
    │   ├── StartButton.tsx
    │   ├── PauseResumeButton.tsx
    │   ├── EndButton.tsx
    │   └── SessionStateBadge.tsx      # idle / running / paused / ended
    │
    ├── live/
    │   ├── SpeakingIndicator.tsx      # who is speaking now
    │   ├── TranscriptPanel.tsx        # list container, auto-scroll
    │   └── TranscriptLine.tsx         # one turn, colored by speaker
    │
    ├── operator/
    │   ├── OperatorInput.tsx          # text box + send
    │   └── OperatorHistory.tsx        # instructions sent and whether used
    │
    ├── status/
    │   ├── StatusPanel.tsx            # provisional results
    │   └── FieldStatusRow.tsx         # one field: value + source badge
    │
    └── report/
        ├── ReportView.tsx             # final report
        ├── ReportField.tsx            # value, source, quote, confidence
        ├── SourceBadge.tsx            # stated / inferred / unknown / not asked
        ├── SessionList.tsx            # past sessions
        └── AudioPlayer.tsx            # play recording to verify quotes
```

**Component rules**

- One component per file, and each one does one thing.
- Components receive data through props. Only hooks talk to the API or WebSocket.
- Keep TypeScript types in `types/`, matching the backend Pydantic models. These can be generated from the backend's JSON schema later.

---

## 4. Test workflow

1. Start the backend, then the frontend.
2. Enter the property name and room in the browser, then press **Start**.
3. The AI introduces itself in Japanese and asks about the property.
4. You answer as the agent, including vague answers.
5. The AI asks follow-up questions and the remaining questions.
6. Optional: type operator instructions in the browser.
7. Press **End**. The AI closes politely, and the backend saves the transcript and audio and runs extraction.
8. Review the report in the browser, and play the audio to check uncertain quotes.

---

## 5. What the AI asks

For Version 1, there are three main questions.

| # | Question | Japanese | Report field |
|---|---|---|---|
| 1 | Is the property still available? | こちらの物件は、まだ募集中でしょうか。 | `availability` |
| 2 | Are there any applications? | すでに申込みは入っていますか。 | `applications` |
| 3 | Are foreign applicants accepted? | 外国籍でも申込みは可能でしょうか。 | `foreign_applicants` |

The AI asks these naturally, one at a time, and waits for each answer. It does not repeat a question that has already been clearly answered.

## 6. Example conversation

> **AI:** お忙しいところ失礼いたします。AIアシスタントです。物件の空室状況についてお伺いしてもよろしいでしょうか。
> **Agent:** はい、どうぞ。
> **AI:** シティハウス東京新橋の712号室は、まだ募集中でしょうか。
> **Agent:** 現在、申込みが入っていますが、まだ契約にはなっていません。
> **AI:** 承知しました。外国籍の方でも申込みは可能でしょうか。
> **Agent:** 管理会社に確認が必要です。

The AI should record the first answer as "an application exists". It is **not** a confirmed vacancy. Foreign-applicant eligibility is still unresolved.

## 7. Operator controls

| Control (browser) | Behavior |
|---|---|
| Start | AI begins speaking Japanese |
| Pause | Pause AI responses |
| Resume | Continue the conversation |
| Status panel | Provisional information, updated live |
| End | Close politely and save the session |
| Operator input | Private instruction for the AI's next suitable turn |

Example instruction: *"Ask whether the property allows pets."*

The AI treats this as an operator instruction, not as something the agent said, and asks at a suitable moment without interrupting. Operator instructions are logged in the transcript with the speaker `operator`.

The status panel is provisional. The final extraction runs after the conversation ends.

---

## 8. JSON report

After the call, a separate text model extracts the information from the full transcript using a strict schema (`extraction/schema.py`).

### Allowed values

| Field | Values |
|---|---|
| `availability` | `available`, `unavailable`, `unknown`, `not_asked` |
| `applications` | `none`, `exists`, `unknown`, `not_asked` |
| `foreign_applicants` | `accepted`, `not_accepted`, `conditional`, `unknown`, `not_asked` |
| `source` | `stated`, `inferred`, `none` |
| `confidence` | `high`, `medium`, `low` |

### Meaning of the values

- **stated**: The agent gave the information directly.
- **inferred**: The AI interpreted something the agent didn't say directly.
- **unknown**: The question was asked, but the answer is unresolved.
- **not_asked**: The question was never asked.

### Example output

```json
{
  "property": "シティハウス東京新橋 712",
  "availability": {
    "value": "unknown",
    "source": "none",
    "quote": null,
    "confidence": "high",
    "note": "Agent mentioned an application but did not say whether recruiting continues."
  },
  "applications": {
    "value": "exists",
    "source": "stated",
    "quote": "現在、申込みが入っていますが、まだ契約にはなっていません",
    "confidence": "high"
  },
  "foreign_applicants": {
    "value": "unknown",
    "source": "stated",
    "quote": "管理会社に確認が必要です",
    "confidence": "high"
  },
  "operator_questions": [],
  "follow_up_required": true,
  "follow_up_reasons": [
    "Foreign-applicant eligibility needs confirmation with the management company."
  ]
}
```

Save the transcript and audio so uncertain results can be checked. Transcripts can contain recognition errors, so check quotes against the audio when needed.

---

## 9. Acceptance tests

| # | Test | Pass condition |
|---|---|---|
| 1 | Audio connection | AI speaks through headphones and hears the Mac microphone |
| 2 | Japanese conversation | AI starts, waits, and asks the three questions naturally |
| 3 | Ambiguous answers | AI understands 確認します and does not invent a definite answer |
| 4 | Operator instructions | Typed instructions change AI behavior without being read aloud |
| 5 | Interruptions | AI stops speaking when the agent starts talking |
| 6 | Extraction | JSON matches the conversation and includes supporting quotes |
| 7 | Shutdown | App stops and saves transcript, audio, and report |
| 8 | Frontend ↔ backend | Buttons control the session; transcript and status update live |
| 9 | Reconnect | Reloading the browser reconnects to a running session without stopping it |

### Scenarios (at least five)

1. Available property
2. Unavailable property
3. Existing application
4. Unclear answer
5. Agent cannot confirm foreign-applicant eligibility

**Acceptance criterion:** The app accurately records facts the agent stated and never presents unsupported information as confirmed. Any mistakes stay visible in the results.

---

## 10. Build order (small steps)

Each step should work and be committed before the next one starts.

**Backend first, tested with `cli.py`**

1. Project setup: FastAPI skeleton, `config.py`, `.env`, linting, test runner
2. `audio/devices.py`: list devices and select the Mac mic and headphones
3. `audio/mic_input.py` + `speaker_output.py`: echo test (mic → headphones)
4. `agent/realtime_session.py`: connect to OpenAI Realtime; AI speaks one Japanese sentence
5. `agent/questions.py` + `instructions.py`: full three-question conversation in the CLI → **tests 1, 2, 5**
6. `transcript/transcript_log.py` + `audio/recorder.py` + `storage/session_store.py` → **test 7**
7. `control/state_machine.py` + `operator_queue.py` in the CLI → **tests 3, 4**
8. `extraction/schema.py` + `extractor.py` → **test 6**

**Connect the backend to the network**

9. `events/event_bus.py` + `api/websocket.py`
10. `api/routes_*.py`, tested with curl or the FastAPI docs page

**Frontend**

11. Vite + React + TS setup, `types/`, `api/httpClient.ts`
12. `useEventSocket` + `ConnectionIndicator`
13. Session controls: `PropertyForm`, Start, Pause/Resume, End, `SessionStateBadge`
14. Live view: `TranscriptPanel`, `TranscriptLine`, `SpeakingIndicator`
15. `OperatorInput` + `OperatorHistory`
16. `StatusPanel` + `FieldStatusRow`
17. `ReportView`, `ReportField`, `SourceBadge`, `SessionList`, `AudioPlayer` → **tests 8, 9**

**Finish**

18. Run all five scenarios and record the results

Version 1 is complete when all acceptance tests pass repeatedly.

---

## 11. Not in Version 1

- Zoom, BlackHole, Twilio, phone numbers
- Automatic calling
- AWS deployment
- Database server (files on disk are enough)
- User accounts or login

After Version 1, the same backend conversation logic is reused with Zoom + BlackHole for real phone calls. Only the audio device selection should need to change.

## 12. Notes for later

- When making real calls, decide how the AI says it is an AI and whether it says the call is recorded.
- Starting point for the voice code: [OpenAI Realtime Agents Python Quickstart](https://openai.github.io/openai-agents-python/realtime/quickstart/)