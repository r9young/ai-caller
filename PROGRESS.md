# Progress Notes

Progress against the build order in [plan.md](plan.md).

**Last updated:** 2026-11-24
**Status:** The Version 1 backend is complete, and real phone calls through Zoom work. Still open: a real-call test of the newest operator controls, the real frontend (steps 11–17, deferred), and the formal scenario run (step 18, deferred).

**Tests:** 111 backend + 17 zoom-bridge, all passing. `main` is at `773bad9` (PR #13).

---

## How a call works now

1. **Paste a SUUMO link** on the test page (`http://127.0.0.1:8000/test`). The app reads that one page (building, room, layout, size, rent, agency name and phone) and you **Save & use** it.
2. **Call via Zoom.** Zoom Phone dials the agency. The AI waits silently while it rings and opens once the agent has answered.
3. **The AI handles the call** in polite Japanese:
   - It introduces itself confidently (「橋本様の代理のAIアシスタントです。賃貸物件の件でお電話いたしました。物件は、SUUMOに掲載されている〇〇です。」) and asks the three questions one at a time, skipping any already answered.
   - It answers the agent's questions about the client from the **answer booklet**, and about the property from the **listing**.
   - It always says yes to a **viewing** but never agrees to a date itself.
   - When the agent wants to *give* something (their number, name…), it **takes it down** and repeats it back.
   - When it doesn't know an answer: 「メモしておきまして、橋本に申し伝えます。橋本から改めてお電話でご連絡いたします。」
   - It **ends the call by itself** after its closing line.
4. **During the call** you can watch the live transcript and **provisional status**, and use:
   - **Pause / Resume** the AI
   - a **typed private instruction** (the agent never hears it)
   - **Jump in** to talk to the agent yourself while the AI listens
   - **Ask AI** privately (hold ⌥ Option; the answer comes only in your headphones)
   - **Hand back** to the AI
5. **After the call:**
   - The call is saved (transcript, both audio sides, mixed audio) and a **report** is written: availability, applications and foreign applicants, each with the agent's exact words, plus the agent's questions, messages they gave, viewing offers, and follow-ups.
   - **Past calls** lists every call with its results. Open one to read the report and transcript and play the recording.
   - **Open questions** are highlighted. Answer them once with **Add to booklet**, and the AI knows the answer on every later call. Or **call the agency back**.

---

## Build order status

| Step | What | Status |
| --- | --- | --- |
| 1 | Project setup (FastAPI, config, lint, tests) | ✅ |
| 2 | Audio device selection | ✅ |
| 3 | Mic input, speaker output, echo test | ✅ |
| 4 | Voice AI connection | ✅ Switched from the Realtime Agents SDK to **OpenAI Live** (`gpt-live-1.1`, voice `harema`) |
| 5 | Three-question conversation | ✅ Plus turn-taking, pace, clarity, message-taking and call-ending rules |
| 6 | Save transcript + recording | ✅ Saved during the call, so a crash loses at most 2 s |
| 7 | Pause/resume + operator instructions | ✅ Plus Jump in / Hand back and Ask AI (beyond the plan) |
| 8 | JSON report | ✅ Plus agent questions, messages, viewing, and a quote check |
| 9 | Event bus + WebSocket | ✅ `WS /ws` with the plan's event names |
| 10 | API routes | ✅ `/session/*`, `/sessions/*` (past calls, report, transcript, audio, follow-ups) |
| 11–17 | React + TypeScript frontend | ⏸ **Deferred.** The test page stands in for it |
| 18 | Run the five scenarios | ⏸ **Deferred** |

## Added beyond the original plan

| Feature | Where |
| --- | --- |
| **Real phone calls through Zoom Phone** (BlackHole virtual cables, one-click dialing) | `zoom-bridge/`, `backend/app/calling/` |
| **SUUMO listing reader** (variable per-call information) | `backend/app/listings/` |
| **Answer booklet** (static client information, grows from open questions) | `backend/app/booklet/`, data in `backend/data/booklet.yaml` |
| **Live provisional status** during the call | `backend/app/extraction/status_preview.py` |
| **Open questions** follow-up (highlight, Add to booklet, Call back) | `backend/app/storage/followups.py` |
| Network announcements and voicemail recognised before the AI speaks | `backend/app/agent/network_messages.py` |

## Acceptance tests (plan section 9)

| # | Test | Status |
| --- | --- | --- |
| 1 | Audio connection | ✅ |
| 2 | Japanese conversation, three questions | ✅ Including a real Zoom call to a Japanese mobile |
| 3 | Ambiguous answers (確認します) | ✅ |
| 4 | Operator instructions change behaviour without being read aloud | ⚠️ Built; **real-call test pending** |
| 5 | Interruptions | ⚠️ Rules in place; **real-call test pending** |
| 6 | Report matches the call, with quotes | ✅ Verified on several real calls |
| 7 | Shutdown saves transcript, audio, report | ✅ |
| 8 | Frontend ↔ backend live | ⚠️ Works with the test page; the real frontend is deferred |
| 9 | Browser reload reconnects to a running call | ⚠️ Should work; **not yet tested deliberately** |

---

## What's left

### Next (needs the operator)

- **A real-call test with headphones** covering acceptance tests 4, 5 and 9:
  - talk over the AI
  - Pause / Resume
  - send a typed instruction
  - Jump in, then Ask AI (⌥ Option), then Hand back
  - reload the page mid-call
  - then open the call under Past calls

  Restart the backend after connecting the headphones; the device list is read at startup.

### Fixes and improvements

- Refresh the audio device list on each call, so plugging in headphones doesn't need a restart.
- Make the USB headset's own mic usable (open its mic and output as one combined stream).
- Voicemail: optionally leave a short message instead of ending the call.
- An "AI, …" wake word as an alternative to holding ⌥ Option.
- The report checks the AI's statements about the client against the booklet.

### Housekeeping

- The saved listings in `backend/data/listings/` have the operator's own mobile as the agency phone (from testing). Re-read the SUUMO links before calling real agencies.
- Optionally rebuild the transcript of the 2026-11-23 18:10 test call from its audio (its transcript was lost to a server auto-reload, which is now disabled by default).
- Update `plan.md` (it still describes the Realtime SDK and a terminal-only setup).
- Commit the parked `phone-bridge/` (iPhone/FaceTime route) to its own branch, and delete old merged branches.

### Deferred

- The real React + TypeScript frontend (steps 11–17). The full API it needs already exists.
- Step 18: run the five scenarios and record the results.

---

## How to run

```bash
# Phone calls through Zoom (recommended): backend wired to the BlackHole cables
cd zoom-bridge && uv run python cli.py check      # cables, Zoom, listening device
cd zoom-bridge && uv run python cli.py backend    # then open http://127.0.0.1:8000/test

# Local test with your own mic and speakers/headset
cd backend && uv run python -m app.main

# Tests
cd backend && uv run pytest
cd zoom-bridge && uv run pytest
```

**Zoom setup (once):** Zoom Phone account. In the Zoom call window, Speaker = **BlackHole 2ch** and Microphone = **BlackHole 16ch** (see `uv run python cli.py zoom-settings`).

## Decisions and findings

| Decision / finding | Why |
| --- | --- |
| OpenAI **Live** (`gpt-live-1.1`) instead of the Realtime Agents SDK | The operator's chosen model. Live only speaks while input audio flows, and it streams silence back between turns |
| Voice `harema` + "speak slowly" rules | About 15% slower than `shida`. The Live API has no speed setting |
| Turn-taking, pace and interruptions are steered by instructions | The Live API has no turn-detection settings for WebSocket sessions |
| **Zoom Phone** for real calls; the iPhone/FaceTime route is parked | "Calls from iPhone" never accepted the Mac's request on this setup |
| **SUUMO** listings only | SUUMO shows the agency's direct 03- number. HOME'S uses 0037 tracking numbers, which internet phones like Zoom can't call |
| Two BlackHole cables (2ch: agent to AI, 16ch: AI to agent) | So the AI never hears itself. BlackHole 2ch's volume sometimes resets to 56%, so `check` and `call` fix it automatically |
| Jump in / Ask AI need headphones | On loudspeakers the operator mic would echo the agent back into the call |
| No server auto-reload by default (`SERVER_RELOAD`) | An auto-reload killed a live call during development |
| Personal data stays out of git | The booklet, listings, recordings and `.env` live in git-ignored folders |
| Small files (about 100 lines max), one job per file | Easier to follow (the operator's preference) |
| One branch per change, merged through a pull request after testing | `main` stays working (PRs #1–#13) |
