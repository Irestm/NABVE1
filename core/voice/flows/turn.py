from __future__ import annotations

import threading
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any, TypeVar

from core.dispatcher import CommandDispatcher
from core.i18n import Message, t
from core.logger import get_logger
from core.models import AssistantState, CommandResponse, CommandStatus
from core.state import state_manager
from core.voice import audio_io
from core.voice.barge_in import BargeInMonitor
from core.voice.config import VoiceSettings
from core.voice.intent import Command, is_affirmative
from core.voice.interruption import TurnCancelled, run_cancellable
from core.voice.responses import localize_response, not_understood
from core.voice.stt import SpeechToText
from core.voice.tts import TextToSpeech

logger = get_logger(__name__)

T = TypeVar("T")

FlowResult = tuple[Command | None, bool]


@dataclass
class DialogMemory:
    """One-line short-term memory of the previous exchange, passed to the AI
    as a context hint so "а сегодня?" makes sense after "погода завтра"."""

    last_exchange: str | None = None


@dataclass(frozen=True)
class VoiceTurn:
    """One conversational turn: who is listening, who is speaking, in which
    language, and the steps every scenario in this package is built from
    (say, ask a question, ask yes/no, run something cancellable).

    Every step that speaks reports a stop-word barge-in, which the scenario
    must pass up unchanged until it reaches VoiceAssistantLoop._run (which
    then pauses): `say`/`speak` return True, `ask_*` return None. An unheard
    question is never treated as an answer.

    `response_language` is what the assistant speaks; `spoken_language` is
    what the user was detected speaking. They differ when a response
    language override is set."""

    dispatcher: CommandDispatcher
    settings: VoiceSettings
    stop_event: threading.Event
    paused_event: threading.Event
    end_discussion: threading.Event
    barge_in: BargeInMonitor
    dialog: DialogMemory
    speak_safely: Callable[[TextToSpeech, str, str], bool]
    command_stt: SpeechToText
    tts: TextToSpeech
    response_language: str
    spoken_language: str

    def text(self, message: Message, **params: object) -> str:
        return t(message, self.response_language, **params)

    def speak(self, text: str) -> bool:
        """Speaks without touching the displayed state — for a scenario with
        a state of its own (see discussion.py). Otherwise use `say`."""
        return self.speak_safely(self.tts, text, self.response_language)

    def say(self, text: str) -> bool:
        state_manager.set_state(AssistantState.SPEAKING)
        return self.speak(text)

    def say_not_understood(self) -> bool:
        return self.say(not_understood(self.response_language))

    def say_response(self, response: CommandResponse) -> bool:
        return self.say(localize_response(response, self.response_language))

    def ask_free_text(self, question: str, *, detail: str = "Жду ответа") -> str | None:
        """None if the question was interrupted, "" if nothing was heard."""
        if self.say(question):
            return None
        state_manager.set_state(AssistantState.LISTENING, detail)
        audio = audio_io.record_until_silence(self.settings, self.stop_event)
        state_manager.set_state(AssistantState.PROCESSING)
        return self.command_stt.transcribe(audio).text.strip()

    def ask_yes_no(self, question: str, answer_language: str, *, detail: str = "Жду подтверждения") -> bool | None:
        """None if the question was interrupted."""
        if self.say(question):
            return None
        return self.listen_yes_no(answer_language, detail=detail)

    def listen_yes_no(self, answer_language: str, *, detail: str = "Жду подтверждения") -> bool:
        state_manager.set_state(AssistantState.LISTENING, detail)
        audio = audio_io.record_confirmation(self.settings, self.stop_event)
        state_manager.set_state(AssistantState.PROCESSING)
        return is_affirmative(self.command_stt.transcribe(audio).text, answer_language)

    def run(self, coro: Coroutine[Any, Any, T]) -> T:
        """Raises TurnCancelled if the stop word is heard meanwhile."""
        return run_cancellable(coro, self.barge_in, self.response_language)

    def run_or_none(self, coro: Coroutine[Any, Any, T], failure_message: str) -> T | None:
        """Like `run`, but a failure is logged and becomes None.
        TurnCancelled still propagates: a cancelled turn is not a failure."""
        try:
            return self.run(coro)
        except TurnCancelled:
            raise
        except Exception:
            logger.exception(failure_message)
            return None

    def dispatch_announced(self, command_name: str, params: dict[str, Any]) -> CommandResponse:
        """Dispatches a dangerous command and confirms it right away. Only
        for scenarios that have already passed their own real gate — an
        uninterrupted announcement of what is about to happen, or a spoken
        "yes" to a question naming the exact content. The generic
        "Требуется подтверждение" prompt would be a redundant second
        question there."""
        response = self.run(self.dispatcher.dispatch(command_name, params))
        if response.status == CommandStatus.CONFIRMATION_REQUIRED and response.token:
            response = self.run(self.dispatcher.confirm(response.token, True))
        return response
