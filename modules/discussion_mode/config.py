from __future__ import annotations

DISCUSSION_ENTER_PHRASE_KEY = "discussion_enter_phrase"
DISCUSSION_EXIT_PHRASE_KEY = "discussion_exit_phrase"

DEFAULT_ENTER_PHRASES: tuple[str, ...] = (
    "давай подискутируем",
    "давай подискутируем втроём",
    "режим дискуссии",
    "включи режим дискуссии",
    "давай обсудим втроём",
)

DEFAULT_EXIT_PHRASES: tuple[str, ...] = (
    "выйди из режима дискуссии",
    "выйти из режима дискуссии",
    "хватит слушать",
    "прекрати дискуссию",
    "закончи дискуссию",
    "вийди з режиму дискусії",
    "закінчи дискусію",
    "leave discussion mode",
    "end the discussion",
)

SPEAKER_PITCH_GAP_HZ = 35.0
