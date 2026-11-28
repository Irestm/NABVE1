from __future__ import annotations

import random

from core.voice import gender as gender_module
from modules.user_profile import service_layer as profile_service_layer
from modules.user_profile.domain import CONFIRMATION_PHRASE_ENABLED_KEY
from modules.user_profile.uow import ProfileUnitOfWork

_MALE_PHRASES = ("Да, сэр", "Слушаюсь, сэр", "Выполняю, сэр")
_FEMALE_PHRASES = ("Да, мэм", "Слушаюсь, мэм", "Выполняю, мэм")

_last_phrase: str | None = None


def is_enabled() -> bool:
    return profile_service_layer.get_fact(ProfileUnitOfWork(), CONFIRMATION_PHRASE_ENABLED_KEY) == "1"


def get_confirmation_phrase() -> str:
    """Picks a gendered acknowledgement phrase, read fresh from the profile
    every call (like STOP_WORD_KEY etc. in pipeline.py) so a gender change in
    settings takes effect on the very next command. Avoids repeating the
    same phrase twice in a row when more than one variant is available."""
    global _last_phrase
    phrases = _FEMALE_PHRASES if gender_module.get_user_gender() == "female" else _MALE_PHRASES
    candidates = [phrase for phrase in phrases if phrase != _last_phrase] or list(phrases)
    phrase = random.choice(candidates)
    _last_phrase = phrase
    return phrase
