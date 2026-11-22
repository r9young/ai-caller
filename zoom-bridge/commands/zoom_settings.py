"""`cli.py zoom-settings`: the one-time Zoom settings this bridge needs."""

import argparse

from bridge.cables import AGENT_CABLE, AI_CABLE

CHECKLIST = f"""\
Zoom settings (zoom.us app → Settings → Audio), set once:

  Speaker:     {AGENT_CABLE}     (the agent's voice goes to the AI)
  Microphone:  {AI_CABLE}    (the AI's voice goes into the call)

  [ ] Untick "Automatically adjust microphone volume"
  [ ] Background noise suppression: Low (or off)
  [ ] Tick "Show in-meeting option to enable Original sound" and turn Original sound on

During each call, in the Zoom call window: click the arrow ^ next to Mute and check
  Speaker = {AGENT_CABLE} and Microphone = {AI_CABLE}. Zoom Phone can ignore the
  general settings above, and then the AI hears nothing.

Zoom Phone (Settings → Phone): make sure Zoom Phone is active and you can call out.
Do a normal test call from the Zoom app first, with your own headset, before using
this bridge.
"""


def run(_: argparse.Namespace) -> int:
    print(CHECKLIST)
    return 0


def register(sub: argparse._SubParsersAction) -> None:
    sub.add_parser("zoom-settings", help="show the Zoom settings to set once").set_defaults(
        func=run
    )
