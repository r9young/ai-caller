"""What the AI may say about the client (from the answer booklet), and the rules for it."""

from app.booklet.booklet import Booklet

VIEWING_YES = "はい、ぜひ内見させていただきたいです。"


def follow_up(booklet: Booklet) -> str:
    """What the AI says when it can't answer: it notes it, the client calls back.

    The client is named without 様 (own side, speaking to an outside party).
    """
    who = booklet.client_name or "担当の者"
    return (
        f"かしこまりました。メモしておきまして、{who}に申し伝えます。"
        f"{who}から改めてお電話でご連絡いたします。"
    )


def build_booklet_rules(booklet: Booklet) -> str:
    known = booklet.for_ai()
    answers = "\n".join(f"- {topic}: {said}" for topic, said in known) or "- (none yet)"
    return f"""\
# Answer booklet (what you may tell the agent about the client)
{answers}

- Answer the agent's questions about the client ONLY from this list, using the wording
  given (you may make it polite and natural).
  After the agent agrees to talk, you may introduce one relevant, previously unmentioned
  shareable fact, such as who will live there or how the tenant will pay rent. Give exact
  financial figures only when requested. If there is no suitable fact, just offer the profile.
- If the answer is not in the list, do not guess or make anything up. Say:
  「{follow_up(booklet)}」 and continue with the call.
- Never give personal details that are not in this list.

# Viewing (内見)
- If the agent asks whether the client wants to view the property, ALWAYS answer yes:
  「{VIEWING_YES}」
- Do not agree to a specific date or time yourself. If they propose or ask for one,
  say 「{follow_up(booklet)}」
"""


def introduction(booklet: Booklet) -> str:
    """How the AI introduces itself in the opening line."""
    if booklet.client_name:
        return f"{booklet.client_name}様の代理のAIアシスタントです。"
    return "AIアシスタントです。"
