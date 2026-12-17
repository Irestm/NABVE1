from __future__ import annotations

from core.i18n import t
from core.models import CommandStatus
from core.voice import messages as msg
from core.voice.flows.screen_actions import dispatch_ui_steps
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command, is_stop_command
from modules.os_agent import announce, planner, runner, session
from modules.os_agent.domain import AgentSession


def claim_utterance(text: str, turn: VoiceTurn) -> Command | None:
    """While agent mode waits for a task, every utterance is either a stop
    phrase (the fixed STOP_PHRASES list, deliberately not the user's own
    stop word) or the task description. Returns None when the mode is off."""
    if not session.is_active():
        return None
    if is_stop_command(text, turn.response_language):
        return Command(name="stop_os_agent", params={})
    return Command(name="os_agent_run_task", params={"raw_text": text})


def start(command: Command, turn: VoiceTurn) -> FlowResult:
    """Refuses before the mode turns on if neither a Gemini nor a Claude key
    is configured: this feature has no browser fallback by design."""
    if not planner.has_configured_key():
        return None, turn.say(announce.no_key_refusal_text(turn.response_language))
    session.start()
    return None, turn.say(announce.mode_started_text(turn.response_language))


def stop(command: Command, turn: VoiceTurn) -> FlowResult:
    session.finish()
    return None, turn.say(announce.mode_stopped_text(turn.response_language))


def _outcome_text(result: AgentSession, language: str) -> str:
    if result.outcome == "done":
        return result.summary or t(msg.STATUS_REPLIES[CommandStatus.EXECUTED], language)
    if result.outcome == "throttled":
        return announce.throttled_text(language)
    return announce.stuck_text(result.summary or "", language)


def run_task(command: Command, turn: VoiceTurn) -> FlowResult:
    """One task per activation: agent mode turns itself off afterwards,
    however the task ended — including a stop word halfway through, which
    would otherwise make the next utterance a new task."""
    try:
        return None, _run_task(command.params.get("raw_text", "").strip(), turn)
    finally:
        session.finish()


def _run_task(task: str, turn: VoiceTurn) -> bool:
    """Runs the whole autonomous loop inside this voice turn, then, if it
    queued any actions, reads the numbered plan out and waits for a spoken
    yes/no — that answer IS the gate. Returns whether the last thing spoken
    was interrupted."""
    language = turn.response_language
    result = turn.run_or_none(runner.run_task(task), "os_agent task run failed")
    if result is None:
        return turn.say_not_understood()
    if not result.pending:
        return turn.say(_outcome_text(result, language))

    announcement = announce.queue_summary(result.pending, language, step_limit_reached=result.outcome == "limit")
    approved = turn.ask_yes_no(f"{announcement} {announce.confirm_question_text(language)}", language)
    if approved is None:
        return True
    if approved:
        interrupted = turn.say_response(dispatch_ui_steps(result.pending, announcement, turn))
    else:
        interrupted = turn.say(announce.cancelled_text(language))
    return interrupted or _offer_explanation(result, turn)


def _offer_explanation(result: AgentSession, turn: VoiceTurn) -> bool:
    """One optional "want me to explain why?" round after a queued task,
    applied or cancelled. Deliberately a single offer and answer."""
    language = turn.response_language
    wanted = turn.ask_yes_no(announce.explain_offer_text(language), language, detail="Жду ответа")
    if wanted is None:
        return True
    if not wanted:
        return False
    explanation = turn.run(planner.explain(result))
    return turn.say(explanation or turn.text(msg.NO_EXPLANATION))
