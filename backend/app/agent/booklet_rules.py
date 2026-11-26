"""What the AI may say about the client (from the answer booklet), and the rules for it."""

from app.booklet.booklet import Booklet

VIEWING_YES = "はい、ぜひ内見させていただきたいです。"

TENANT_INTRODUCTION = (
    "Introduce the tenant slowly, one short sentence at a time. While the agent is listening, "
    "continue with the next relevant booklet fact after a brief breath, without asking for a "
    "reply between facts. Pick two or three different, previously unmentioned details if "
    "available: who will live there, how rent will be paid, or the tenant's plans. "
    "Use only the shareable wording; volunteer neither exact financial figures nor identifiers. "
    "As soon as the agent speaks, stop and listen. Answer a question before continuing. "
    "If it was only a listening acknowledgment, resume from the next unsaid point. "
    "When the introduction is complete or there are no more suitable facts, offer to send "
    "the income and future-plans profile by email, then wait for their reply."
)


def build_booklet_rules(booklet: Booklet) -> str:
    known = booklet.for_ai()
    answers = "\n".join(f"- {topic}: {said}" for topic, said in known) or "- (none yet)"
    return f"""\
# Answer booklet (what you may tell the agent about the client)
{answers}

- Answer the agent's questions about the client ONLY from this list, using the wording
  given (you may make it polite and natural). Give exact financial figures only when requested.
- Never give personal details that are not in this list.

# Viewing (内見)
- If the agent asks whether the client wants to view the property, ALWAYS answer yes:
  「{VIEWING_YES}」
- Leave specific viewing dates and times for the client to confirm.
"""
