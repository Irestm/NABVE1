from __future__ import annotations

from core.voice import messages as msg
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command


def analyze_active_editor(command: Command, turn: VoiceTurn) -> FlowResult:
    """ "analyze_active_editor": always asks what to do with the code — it
    can't be guessed from a bare "проанализируй код"."""
    instruction = turn.ask_free_text(turn.text(msg.WHAT_WITH_CODE), detail="Слушаю задачу")
    if instruction is None:
        return None, True
    if not instruction:
        return None, turn.say_not_understood()
    return Command(name=command.name, params={"instruction": instruction}), False
