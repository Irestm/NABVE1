from __future__ import annotations

from dataclasses import replace

from core.i18n import language_scope
from core.models import AssistantState
from core.state import state_manager
from core.voice import audio_io, confirmation_phrase, special_phrases
from core.voice import messages as msg
from core.voice.flows.turn import FlowResult, VoiceTurn
from core.voice.intent import Command, is_stop_command
from core.voice.interruption import TurnCancelled
from modules.discussion_mode import detector, opinion, speaker_diarization
from modules.discussion_mode import messages as discussion_msg
from modules.discussion_mode.config import DISCUSSION_EXIT_PHRASE_KEY
from modules.discussion_mode.state import session
from modules.user_profile import service_layer as profile_service_layer
from modules.user_profile.domain import ASSISTANT_NAME_KEY
from modules.user_profile.uow import ProfileUnitOfWork


def start(command: Command, turn: VoiceTurn) -> FlowResult:
    """The discussion is held in the language the user spoke, regardless of
    any response language override."""
    with language_scope(turn.spoken_language):
        return None, run(replace(turn, response_language=turn.spoken_language))


def _ended_by_button(turn: VoiceTurn) -> bool:
    if not turn.end_discussion.is_set():
        return False
    turn.end_discussion.clear()
    return True


def _give_opinion(assistant_name: str | None, turn: VoiceTurn) -> bool:
    transcript = session.transcript_since_last_opinion()
    state_manager.set_state(AssistantState.THINKING, "Обдумываю мнение")
    try:
        text = turn.run(opinion.build_opinion(transcript, assistant_name, turn.response_language))
    except TurnCancelled:
        return True
    session.mark_opinion_given()
    state_manager.set_state(AssistantState.SPEAKING)
    if confirmation_phrase.is_enabled() and turn.speak(confirmation_phrase.get_confirmation_phrase()):
        return True
    return turn.speak(text)


def run(turn: VoiceTurn) -> bool:
    """modules/discussion_mode. While active, nothing said is classified as
    a command: every line is transcribed, speaker-tagged (pitch heuristic)
    and kept in memory only. "Что думаешь, <имя>" makes the assistant give
    its view of the buffer; the exit phrase, the "Закончить дискуссию"
    button, a stop phrase or the stop word leave the mode. Returns True on
    a stop-word barge-in, which also pauses the outer loop."""
    custom_exit = profile_service_layer.get_fact(ProfileUnitOfWork(), DISCUSSION_EXIT_PHRASE_KEY)
    assistant_name = profile_service_layer.get_fact(ProfileUnitOfWork(), ASSISTANT_NAME_KEY)

    turn.end_discussion.clear()
    session.activate()
    state_manager.set_state(AssistantState.DISCUSSION, "Слушаю беседу")
    try:
        if turn.speak(turn.text(msg.DISCUSSION_OPENER)):
            return True

        while not turn.stop_event.is_set():
            if _ended_by_button(turn):
                return turn.say(turn.text(discussion_msg.ENDING))
            state_manager.set_state(AssistantState.DISCUSSION, "Слушаю беседу")
            audio = audio_io.record_until_silence(
                turn.settings, turn.stop_event, barge_in_stop_event=turn.end_discussion
            )
            if _ended_by_button(turn):
                return turn.say(turn.text(discussion_msg.ENDING))
            if audio.size == 0:
                continue
            text = turn.command_stt.transcribe(audio).text.strip()
            if not text:
                continue

            if special_phrases.check(text, "recording", turn.settings) == "pause":
                turn.paused_event.set()
                return False
            if is_stop_command(text, turn.response_language):
                return False
            if detector.is_exit_phrase(text, custom_exit):
                return turn.say(turn.text(msg.DISCUSSION_LEAVING))

            if detector.is_opinion_request(text, assistant_name):
                if _give_opinion(assistant_name, turn):
                    return True
                continue

            speaker = speaker_diarization.estimate_speaker(audio, turn.settings.sample_rate, session.pitch_centroids)
            session.add_line(speaker, text)
    finally:
        session.deactivate()
    return False
