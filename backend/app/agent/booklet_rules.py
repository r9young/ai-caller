"""What the AI may say about the client (from the answer booklet), and the rules for it."""

from app.booklet.booklet import Booklet

FOLLOW_UP = "かしこまりました。メモしておきますので、確認してから改めてご連絡いたします。"


def build_booklet_rules(booklet: Booklet) -> str:
    known = booklet.for_ai()
    answers = "\n".join(f"- {topic}: {said}" for topic, said in known) or "- (none yet)"
    return f"""\
# Answer booklet (what you may tell the agent about the client)
{answers}

- Answer the agent's questions about the client ONLY from this list, using the wording
  given (you may make it polite and natural). Share only what was asked.
- If the answer is not in the list, do not guess or make anything up. Say:
  「{FOLLOW_UP}」 and continue with the call.
- Never give personal details that are not in this list.
"""


def introduction(booklet: Booklet) -> str:
    """How the AI introduces itself in the opening line."""
    if booklet.client_name:
        return f"{booklet.client_name}様の代理のAIアシスタントです。"
    return "AIアシスタントです。"
