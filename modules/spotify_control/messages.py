from __future__ import annotations

from core.i18n import Message

NOT_FOUND = Message(
    "Не нашёл в Spotify ничего по запросу «{query}».",
    "Не знайшов у Spotify нічого за запитом «{query}».",
    "I found nothing on Spotify for “{query}”.",
)
PLAYING_TRACK = Message(
    "Включаю в Spotify: {artist} — {track}.",
    "Вмикаю в Spotify: {artist} — {track}.",
    "Playing on Spotify: {artist} — {track}.",
)
NEXT_TRACK = Message("Следующий трек.", "Наступний трек.", "Next track.")
PREVIOUS_TRACK = Message("Предыдущий трек.", "Попередній трек.", "Previous track.")
NOW_PLAYING = Message(
    "Сейчас играет: {artist} — {track}.", "Зараз грає: {artist} — {track}.", "Now playing: {artist} — {track}."
)
NOW_PAUSED = Message(
    "Сейчас на паузе: {artist} — {track}.", "Зараз на паузі: {artist} — {track}.", "Now paused: {artist} — {track}."
)
