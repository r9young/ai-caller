# Zoom bridge

Connects **Zoom Phone** calls (made in the Zoom desktop app) to the AI backend, using two
BlackHole virtual cables. Separate from `backend/`; the two only share audio.

```
Zoom call ─► Speaker: BlackHole 2ch  ─► backend (AI hears the agent)
Zoom call ◄─ Mic:     BlackHole 16ch ◄─ backend (agent hears the AI)
                         └─► `cli.py monitor` ─► your headset (both sides)
```

## One-time setup
1. A Zoom account with **Zoom Phone** (paid add-on) that can call out to phone numbers.
2. `brew install --cask blackhole-2ch blackhole-16ch`, then `sudo killall coreaudiod`.
3. Zoom → Settings → Audio: see `uv run python cli.py zoom-settings`.

## Use
```bash
uv sync
uv run python cli.py check                 # cables (auto-fixes volume), Zoom, listen-in
uv run python cli.py backend               # terminal 1: AI backend wired to the cables
uv run python cli.py call 03-1234-5678     # terminal 2: dial in Zoom, listen in
# when the agent answers: press Start on http://127.0.0.1:8000/test
# hang up in Zoom, then Enter in terminal 2
uv run pytest && uv run ruff check .
```
