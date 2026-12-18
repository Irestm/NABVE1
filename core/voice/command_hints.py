from __future__ import annotations

COMMAND_HINTS: dict[str, str] = {
    "ru": (
        "Команды голосовому ассистенту: напомни завтра в 9:00, открой телеграм, сделай громче, закрой вкладку, "
        "выключи компьютер, поставь таймер на 10 минут, включи музыку в Spotify."
    ),
    "uk": (
        "Команди голосовому асистенту: нагадай завтра о 9:00, відкрий телеграм, зроби гучніше, закрий вкладку, "
        "вимкни комп'ютер, постав таймер на 10 хвилин, увімкни музику у Spotify."
    ),
    "en": (
        "Voice assistant commands: remind me tomorrow at 9:00, open Telegram, turn it up, close the tab, "
        "shut down the computer, set a timer for 10 minutes, play music on Spotify."
    ),
}
"""What Whisper is told it is about to hear. It then prefers "открой" to
"открою" and short commands to film subtitles."""
