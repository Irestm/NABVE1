from __future__ import annotations

import threading

from core.logger import get_logger
from core.models import AssistantState
from core.state import state_manager
from core.voice.phrase_matching import fuzzy_matches_any, with_transliterated_variant
from modules.user_profile import service_layer as profile_service_layer
from modules.user_profile.domain import STOP_WORD_KEY
from modules.user_profile.uow import ProfileUnitOfWork

logger = get_logger(__name__)

_PAUSED_HINT = "Скажите стоп-слово ещё раз, чтобы продолжить"


def show_paused() -> None:
    state_manager.set_state(AssistantState.PAUSED, _PAUSED_HINT)


def pause_if_stop_word(text: str, paused_event: threading.Event, *, context: str) -> bool:
    """Checks already transcribed text against the user's stop word (with a
    Latin-transliterated variant: a short single-word transcription often
    comes back in the wrong alphabet). On a match pauses the loop and
    returns True, so the caller drops `text` instead of treating it as a
    command or a question. `context` only flavors the log line.

    Every place that transcribes speech outside the wake-word listener needs
    this check: without it in the follow-up window, the stop word was once
    sent to the AI as an ordinary question."""
    stop_word = profile_service_layer.get_fact(ProfileUnitOfWork(), STOP_WORD_KEY)
    if not stop_word or not fuzzy_matches_any(text, with_transliterated_variant(stop_word)):
        return False
    paused_event.set()
    show_paused()
    logger.info("Stop word heard %s; pausing", context)
    return True
