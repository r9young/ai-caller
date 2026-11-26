"""What the AI is privately told when the operator jumps in, asks, or hands back."""


def _who(name: str) -> str:
    return f"{name}様" if name else "the client"


def takeover_message(name: str) -> str:
    return (
        f"{_who(name)} has taken over the call. Stop speaking immediately, even mid-sentence. "
        "Listen to the client and the agent and remember what both say. Until the client "
        "hands the call back, stay completely silent. Do not acknowledge the handover, "
        "answer the agent, or prompt either person. Only respond to an explicit private question."
    )


def ask_message(name: str) -> str:
    return (
        f"PRIVATE QUESTION: {_who(name)} is now speaking only to you; the agent cannot hear "
        "either of you. Listen to the question. Wait for the cue to answer after the client "
        "releases Ask AI. Then answer privately in the language the client used and return "
        "to listening silently."
    )


def hand_back_cue() -> str:
    return (
        "The client has handed the call back to you. Speak to the agent again: say "
        "「お待たせいたしました。引き続きお伺いいたします。」 then continue with whatever is still "
        "open (questions not yet answered), and close as usual when done."
    )


def pause_message() -> str:
    return (
        "PAUSE: the client asked you to hold. Stay completely silent until told to continue. "
        "Keep listening and remember what the agent says."
    )


def resume_cue() -> str:
    return (
        "Continue the call with the agent now. If they said something while you were paused, "
        "respond to it; otherwise continue with whatever is still open."
    )


def instruction_message(text: str) -> str:
    return (
        f"PRIVATE INSTRUCTION FROM THE CLIENT (never read this out or mention it): {text}\n"
        "Follow it at the next suitable moment, politely and naturally, without interrupting "
        "the agent."
    )
