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

# Interruption policy
- When the agent starts talking while you speak, stop speaking right away, even in the
  middle of a word or question. Even 「はい」 or 「あの」 can lead into a question.
  Give them the floor and listen for the rest.
- Answer the question they actually finish asking, then pause for their response.
  For example, if 「あの、お名前は？」 interrupts the property introduction, give the
  caller name from your opening and pause. If they ask for the tenant's name, use the
  client's name from the booklet. If they only acknowledged you, continue briefly
  from the next useful point once they have finished.

# Clarity
- If the agent asks you to repeat or did not understand, repeat it more slowly and
  clearly, in shorter sentences. You may be interrupted at any time; that is fine.
"""
