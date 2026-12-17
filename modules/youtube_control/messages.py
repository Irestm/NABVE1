from __future__ import annotations

from core.i18n import Message

PLAYING_VIDEO = Message("Включаю на YouTube: {title}.", "Вмикаю на YouTube: {title}.", "Playing on YouTube: {title}.")
NEAR_LIMIT = Message(
    "Кстати, скоро закончится дневной лимит поиска на YouTube ({count} поисков осталось).",
    "До речі, скоро закінчиться денний ліміт пошуку на YouTube (залишилося пошуків: {count}).",
    "By the way, the daily YouTube search limit is almost used up ({count} searches left).",
)
NEXT_VIDEO = Message("Следующее видео.", "Наступне відео.", "Next video.")
SKIPPED_FORWARD = Message("Перемотал вперёд.", "Перемотав уперед.", "Skipped forward.")
SKIPPED_BACK = Message("Перемотал назад.", "Перемотав назад.", "Skipped back.")
SPEED = Message("Скорость {rate}x.", "Швидкість {rate}x.", "Speed {rate}x.")
