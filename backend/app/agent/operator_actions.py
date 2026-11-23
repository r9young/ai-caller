"""Operator actions that don't need headphones: pause/resume the AI, typed instructions."""

from app.agent.call_router import CallRouter
from app.agent.operator_messages import instruction_message, pause_message, resume_cue


async def set_paused(router: CallRouter, on: bool) -> None:
    if on == router.paused or router.takeover:
        return  # nothing to change, or the operator is talking anyway
    router.paused = on
    if on:
        router.clear_call_output()  # stop the AI mid-sentence
        if router.live:
            await router.live.add_instructions(pause_message())
    elif router.live:
        await router.live.say(resume_cue())
    await router._announce("AI paused." if on else "AI resumed.")


async def instruct(router: CallRouter, text: str) -> None:
    """A typed private instruction: the AI follows it; the agent never hears it."""
    router.instructions.append(text)
    if router.live:
        await router.live.add_instructions(instruction_message(text))
    if router.emit:  # into the transcript as the operator's note (plan: speaker operator)
        await router.emit(
            {"type": "transcript", "speaker": "operator", "text": f"[instruction] {text}"}
        )
        await router.emit({"type": "info", "message": f"Instruction sent to the AI: {text}"})
