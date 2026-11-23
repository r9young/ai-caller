"""What the AI is privately told when the operator jumps in, asks, or hands back."""


def _who(name: str) -> str:
    return f"{name}様" if name else "the client"


def takeover_message(name: str) -> str:
    return (
        f"{_who(name)} (your client) has joined the call and is now talking with the agent "
        "himself. From now on stay completely silent: do not speak to the agent at all. Keep "
        "listening and remember everything said. Only speak when told the client is asking "
        "you privately."
    )


def ask_message(name: str) -> str:
    return (
        f"PRIVATE QUESTION: {_who(name)} is now speaking only to you; the agent cannot hear "
        "either of you. Answer him briefly in the language he uses (English or Japanese), "
        "e.g. explain or translate what the agent just said. After answering, stay silent "
        "again; the client is still talking with the agent."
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
