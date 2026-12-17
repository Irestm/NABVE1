from __future__ import annotations

from core.models import AssistantState
from core.state import state_manager
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command, is_fitness_exit_command
from modules.fitness_tracker import announce, context_state, fitness_chat, intent_parser, voice_commands


def claim_utterance(text: str, turn: VoiceTurn) -> Command | None:
    """While the fitness context is active it claims EVERY utterance: one
    that matches no fitness intent is a question for fitness_chat, not
    something to hand back to the normal interpreter. Returns None only when
    the context is off."""
    if not context_state.is_active():
        return None
    return Command(name="fitness_utterance", params={"text": text})


def activate(command: Command, turn: VoiceTurn) -> FlowResult:
    context_state.activate()
    fitness_chat.reset_api_key_hint()
    return None, turn.say(announce.context_activated_text(turn.response_language))


def _answer_question(text: str, turn: VoiceTurn) -> bool:
    state_manager.set_state(AssistantState.PROCESSING)
    try:
        reply = turn.run(fitness_chat.answer_question(text, turn.response_language))
    except fitness_chat.FitnessChatError:
        return turn.say_not_understood()
    return turn.say(reply)


def handle_utterance(command: Command, turn: VoiceTurn) -> FlowResult:
    """Exit phrase, free question, or a fitness record — with one clarifying
    round if a required field is missing (e.g. "замерь бицепс" with no
    number)."""
    text = command.params.get("text", "")
    language = turn.response_language

    if is_fitness_exit_command(text, language):
        context_state.deactivate()
        return None, turn.say(announce.context_deactivated_text(language))

    context_state.touch()
    parsed = intent_parser.parse(text)
    if parsed.category is None:
        return None, _answer_question(text, turn)

    if parsed.missing_fields:
        answer = turn.ask_free_text(voice_commands.clarify_question_text(parsed, language))
        if answer is None:
            return None, True
        parsed = voice_commands.merge_followup(parsed, answer)
        if parsed.missing_fields:
            return None, turn.say_not_understood()

    state_manager.set_state(AssistantState.PROCESSING)
    reply = turn.run_or_none(voice_commands.apply_intent(parsed, language), "Applying a fitness intent failed")
    if reply is None:
        return None, turn.say_not_understood()
    return None, turn.say(reply)
