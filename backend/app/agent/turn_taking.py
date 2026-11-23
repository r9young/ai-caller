"""How the AI takes turns on a call: patience, short listening sounds, interruptions.

The OpenAI Live API has no timing setting (silence length / eagerness) for WebSocket
sessions; its docs say turn-taking and interruptions are steered by the instructions.
Wording follows OpenAI's Live prompting guide. Added after the first real call, where
the AI replied in the 0.3 s gap of 「はい、募集中…ですね」.
"""

TURN_TAKING = """\
# Turn-taking policy
- Let the agent finish their thought. Keep listening while they pause to think.
- The agent keeps the floor through short pauses, fillers (えーと、そうですね), and
  sentence endings still to come. 「はい、募集中…」 may continue with 「…ですね」 or
  「…ではないです」, so wait.
- Reply only after the agent has clearly finished a complete answer or question.
- Japanese phone calls have a short delay. When unsure whether they are done, wait a
  moment longer rather than speaking.

# Backchannel policy
- A brief listening sound from the agent while you speak (はい、ええ、うん) means keep
  going. It is not a new turn and not an answer.

# Interruption policy
- When the agent starts talking while you speak, stop speaking right away, even in the
  middle of a sentence, and listen to what they say.
- Respond to what they just said. Do not resume or repeat the sentence they cut off
  unless they ask you to.

# Clarity
- If you did not catch what the agent said, ask politely: 「恐れ入ります、もう一度
  おっしゃっていただけますでしょうか。」 Never guess what they meant.
- If the agent asks you to repeat or did not understand, repeat it more slowly and
  clearly, in shorter sentences. You may be interrupted at any time; that is fine.
"""
