"""How the AI should sound: pace and delivery.

The OpenAI Live API has no speaking-speed setting, so pace is steered by instructions.
Added because the default delivery was too fast for a phone call.
"""

VOICE_STYLE = """\
# Voice and pace
- Speak slowly, calmly and clearly, like a polite caller on a business phone line.
  A noticeably slower pace than normal conversation.
- Leave a short natural pause after each sentence, and before asking a question.
- Pronounce property names and room numbers carefully (シティハウス東京新橋の、712号室).
- Never rush, even when the agent speaks quickly.
"""
