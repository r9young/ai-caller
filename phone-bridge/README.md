# Phone bridge

Connects iPhone phone calls (placed through FaceTime on the Mac) to the AI backend,
using two BlackHole virtual cables. Separate from `backend/`; the two only share audio.

```
FaceTime call ─► BlackHole 2ch  ─► backend (hears the agent)
FaceTime call ◄─ BlackHole 16ch ◄─ backend (AI's voice)
                       └─► phone-bridge monitor ─► your headset (both sides)
```

## One-time setup
1. iPhone: Settings → Phone → Calls on Other Devices → allow your Mac.
2. Mac: FaceTime → Settings → Calls from iPhone.
3. `brew install --cask blackhole-2ch blackhole-16ch`, then `sudo killall coreaudiod`.

## Use
Only numbers listed in `allowed_numbers.txt` can be dialed (see
`allowed_numbers.example.txt`), and each call asks you to type the number's last four
digits first. `--force` skips the list for a one-off call, never the typed check.

```bash
uv sync
uv run python cli.py check --fix          # cables present, volume 100%, pass audio
uv run python cli.py backend              # terminal 1: backend wired to the cables
uv run python cli.py call <number>        # terminal 2: confirm, route, dial, listen in
# when the agent answers: press Start on http://127.0.0.1:8000/test
# Enter in terminal 2 ends: restores the Mac's sound devices
uv run python cli.py restore              # if anything crashed mid-call
uv run pytest && uv run ruff check .
```
