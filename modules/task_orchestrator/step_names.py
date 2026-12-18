from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from core.i18n import Message, t

_STEP_NAMES: dict[str, tuple[Message, str | None]] = {
    "open_app": (Message("открыть «{value}»", "відкрити «{value}»", "open “{value}”"), "target"),
    "close_app": (Message("закрыть «{value}»", "закрити «{value}»", "close “{value}”"), "target"),
    "focus_window": (
        Message("перейти к окну «{value}»", "перейти до вікна «{value}»", "switch to “{value}”"),
        "title",
    ),
    "create_folder": (
        Message("создать папку «{value}»", "створити папку «{value}»", "create the folder “{value}”"),
        "path",
    ),
    "delete_folder": (Message("удалить «{value}»", "видалити «{value}»", "delete “{value}”"), "path"),
    "move_folder": (Message("переместить «{value}»", "перемістити «{value}»", "move “{value}”"), "source"),
    "type_text": (Message("напечатать «{value}»", "надрукувати «{value}»", "type “{value}”"), "text"),
    "press_key": (Message("нажать «{value}»", "натиснути «{value}»", "press “{value}”"), "key"),
    "set_volume": (Message("громкость {value}%", "гучність {value}%", "volume {value}%"), "percent"),
    "set_brightness": (Message("яркость {value}%", "яскравість {value}%", "brightness {value}%"), "percent"),
    "change_volume": (Message("изменить громкость", "змінити гучність", "change the volume"), None),
    "change_brightness": (Message("изменить яркость", "змінити яскравість", "change the brightness"), None),
    "mute": (Message("выключить звук", "вимкнути звук", "mute the sound"), None),
    "unmute": (Message("включить звук", "увімкнути звук", "unmute the sound"), None),
    "toggle_mute": (Message("переключить звук", "перемкнути звук", "toggle the sound"), None),
    "list_windows": (Message("показать список окон", "показати список вікон", "list the windows"), None),
    "minimize_window": (Message("свернуть окно", "згорнути вікно", "minimize the window"), None),
    "close_os_window": (Message("закрыть окно", "закрити вікно", "close the window"), None),
    "close_browser_tab": (Message("закрыть вкладку", "закрити вкладку", "close the tab"), None),
    "lock_screen": (Message("заблокировать экран", "заблокувати екран", "lock the screen"), None),
    "suspend": (Message("спящий режим", "режим сну", "sleep"), None),
    "shutdown": (Message("выключить компьютер", "вимкнути комп'ютер", "shut down the computer"), None),
    "restart": (Message("перезагрузить компьютер", "перезавантажити комп'ютер", "restart the computer"), None),
    "switch_keyboard_layout": (
        Message("сменить раскладку", "змінити розкладку", "switch the keyboard layout"),
        None,
    ),
    "change_system_locale": (
        Message("сменить язык системы", "змінити мову системи", "change the system language"),
        None,
    ),
    "weather_get": (Message("узнать погоду", "дізнатися погоду", "check the weather"), None),
    "calendar_create_event": (
        Message("добавить событие «{value}»", "додати подію «{value}»", "add the event “{value}”"),
        "title",
    ),
    "software_install": (Message("установить «{value}»", "встановити «{value}»", "install “{value}”"), "app"),
    "run_command": (
        Message("выполнить в терминале «{value}»", "виконати в терміналі «{value}»", "run “{value}” in the terminal"),
        "command",
    ),
    "access_command": (Message("база данных", "база даних", "the database"), None),
    "ai_bridge_ask": (Message("спросить ИИ", "запитати ШІ", "ask the AI"), None),
    "ai_bridge_hide_provider": (Message("скрыть вкладку ИИ", "сховати вкладку ШІ", "hide the AI tab"), None),
    "ai_bridge_show_provider": (Message("показать вкладку ИИ", "показати вкладку ШІ", "show the AI tab"), None),
    "ai_bridge_provider_import_session": (
        Message(
            "перенести вход в «{value}» из браузера",
            "перенести вхід у «{value}» з браузера",
            "import the “{value}” sign-in from the browser",
        ),
        "provider",
    ),
    "ai_bridge_provider_login": (
        Message("войти в «{value}»", "увійти в «{value}»", "sign in to “{value}”"),
        "provider",
    ),
    "ai_bridge_provider_logout": (
        Message("выйти из «{value}»", "вийти з «{value}»", "sign out of “{value}”"),
        "provider",
    ),
    "analyze_active_editor": (
        Message("проверить код в редакторе", "перевірити код у редакторі", "check the code in the editor"),
        None,
    ),
    "analyze_code": (Message("проверить код", "перевірити код", "check the code"), None),
    "analyze_github_file": (
        Message("проверить файл с GitHub", "перевірити файл із GitHub", "check the GitHub file"),
        None,
    ),
    "blender_command": (Message("действие в Blender", "дія в Blender", "an action in Blender"), None),
    "calendar_delete_event": (
        Message("удалить событие из календаря", "видалити подію з календаря", "delete the calendar event"),
        None,
    ),
    "calendar_list_upcoming": (
        Message("показать ближайшие события", "показати найближчі події", "show upcoming events"),
        None,
    ),
    "get_volume": (Message("узнать громкость", "дізнатися гучність", "check the volume"), None),
    "get_brightness": (Message("узнать яркость", "дізнатися яскравість", "check the brightness"), None),
    "get_battery_status": (Message("узнать заряд батареи", "дізнатися заряд батареї", "check the battery"), None),
    "get_power_profile": (
        Message("узнать профиль питания", "дізнатися профіль живлення", "check the power profile"),
        None,
    ),
    "set_power_profile": (
        Message("сменить профиль питания", "змінити профіль живлення", "change the power profile"),
        None,
    ),
    "get_assistant_volume": (
        Message(
            "узнать громкость голоса ассистента",
            "дізнатися гучність голосу асистента",
            "check the assistant's voice volume",
        ),
        None,
    ),
    "set_assistant_volume": (
        Message(
            "громкость голоса ассистента {value}%",
            "гучність голосу асистента {value}%",
            "assistant voice volume {value}%",
        ),
        "percent",
    ),
    "change_assistant_volume": (
        Message(
            "изменить громкость голоса ассистента",
            "змінити гучність голосу асистента",
            "change the assistant's voice volume",
        ),
        None,
    ),
    "check_system_updates": (
        Message("проверить обновления системы", "перевірити оновлення системи", "check for system updates"),
        None,
    ),
    "claude_cli_login": (Message("войти в Claude Code", "увійти в Claude Code", "sign in to Claude Code"), None),
    "claude_cli_status": (
        Message("проверить вход в Claude Code", "перевірити вхід у Claude Code", "check the Claude Code sign-in"),
        None,
    ),
    "click": (Message("щёлкнуть мышью", "клацнути мишею", "click the mouse"), None),
    "move_mouse": (Message("передвинуть курсор", "пересунути курсор", "move the cursor"), None),
    "convert_to_pdf": (
        Message("сохранить «{value}» в PDF", "зберегти «{value}» у PDF", "convert “{value}” to PDF"),
        "path",
    ),
    "delayed_cancel": (
        Message("отменить отложенную задачу", "скасувати відкладене завдання", "cancel the delayed task"),
        None,
    ),
    "delayed_list": (
        Message("показать отложенные задачи", "показати відкладені завдання", "show the delayed tasks"),
        None,
    ),
    "discussion_start": (
        Message("включить режим дискуссии", "увімкнути режим дискусії", "start discussion mode"),
        None,
    ),
    "discussion_stop": (Message("выключить режим дискуссии", "вимкнути режим дискусії", "stop discussion mode"), None),
    "edit_pending_message": (Message("изменить сообщение", "змінити повідомлення", "edit the message"), None),
    "edit_text": (Message("изменить текст", "змінити текст", "edit the text"), None),
    "excel_command": (Message("действие в таблице", "дія в таблиці", "an action in the spreadsheet"), None),
    "figma_command": (Message("действие в Figma", "дія у Figma", "an action in Figma"), None),
    "generate_image": (Message("нарисовать изображение", "намалювати зображення", "generate an image"), None),
    "gesture_calibrate": (
        Message("открыть обучение жестам", "відкрити навчання жестам", "open gesture training"),
        None,
    ),
    "gesture_calibrate_cancel": (
        Message("закрыть обучение жестам", "закрити навчання жестам", "close gesture training"),
        None,
    ),
    "gesture_training_done": (
        Message("закончить обучение жестам", "завершити навчання жестам", "finish gesture training"),
        None,
    ),
    "gesture_start": (
        Message("включить управление жестами", "увімкнути керування жестами", "turn on gesture control"),
        None,
    ),
    "gesture_stop": (
        Message("выключить управление жестами", "вимкнути керування жестами", "turn off gesture control"),
        None,
    ),
    "gmail_command": (Message("действие в почте Gmail", "дія в пошті Gmail", "an action in Gmail"), None),
    "hardware_adaptive_status": (
        Message(
            "узнать характеристики компьютера", "дізнатися характеристики комп'ютера", "check the computer's hardware"
        ),
        None,
    ),
    "hide_window": (Message("скрыть окно ассистента", "сховати вікно асистента", "hide the assistant window"), None),
    "show_window": (Message("показать окно ассистента", "показати вікно асистента", "show the assistant window"), None),
    "impress_command": (Message("действие в презентации", "дія в презентації", "an action in the presentation"), None),
    "installer_click_button": (
        Message("нажать кнопку установщика", "натиснути кнопку інсталятора", "press the installer button"),
        None,
    ),
    "list_active_timers": (Message("показать таймеры", "показати таймери", "show the timers"), None),
    "list_capabilities": (
        Message("рассказать о возможностях", "розповісти про можливості", "describe what the assistant can do"),
        None,
    ),
    "list_communication_styles": (
        Message("показать стили общения", "показати стилі спілкування", "show the communication styles"),
        None,
    ),
    "media_next": (Message("следующее видео или трек", "наступне відео або трек", "next video or track"), None),
    "media_pause": (Message("поставить на паузу", "поставити на паузу", "pause playback"), None),
    "media_resume": (Message("продолжить воспроизведение", "продовжити відтворення", "resume playback"), None),
    "messaging_list_watched": (
        Message("показать отслеживаемые контакты", "показати відстежувані контакти", "show the watched contacts"),
        None,
    ),
    "messaging_reply": (Message("ответить на сообщение", "відповісти на повідомлення", "reply to the message"), None),
    "messaging_snooze": (Message("отложить сообщение", "відкласти повідомлення", "snooze the message"), None),
    "messaging_watch_contact": (
        Message(
            "следить за сообщениями контакта", "стежити за повідомленнями контакту", "watch the contact's messages"
        ),
        None,
    ),
    "notes_command": (Message("действие в заметках", "дія в нотатках", "an action in the notes"), None),
    "open_media": (Message("включить музыку или видео", "увімкнути музику або відео", "play music or a video"), None),
    "password_delete": (
        Message("удалить пароль для «{value}»", "видалити пароль для «{value}»", "delete the password for “{value}”"),
        "service",
    ),
    "password_get": (
        Message("показать пароль для «{value}»", "показати пароль для «{value}»", "show the password for “{value}”"),
        "service",
    ),
    "password_store": (
        Message("сохранить пароль для «{value}»", "зберегти пароль для «{value}»", "save the password for “{value}”"),
        "service",
    ),
    "plugin_agent_approve": (
        Message("включить предложенный плагин", "увімкнути запропонований плагін", "enable the suggested plugin"),
        None,
    ),
    "plugin_agent_get_code": (Message("показать код плагина", "показати код плагіна", "show the plugin's code"), None),
    "plugin_agent_list_suggestions": (
        Message("показать предложенные плагины", "показати запропоновані плагіни", "show the suggested plugins"),
        None,
    ),
    "plugin_agent_reject": (Message("отклонить плагин", "відхилити плагін", "reject the plugin"), None),
    "profile_delete": (
        Message(
            "удалить запись профиля «{value}»", "видалити запис профілю «{value}»", "delete the profile entry “{value}”"
        ),
        "key",
    ),
    "profile_forget": (Message("забыть «{value}»", "забути «{value}»", "forget “{value}”"), "key"),
    "profile_get": (
        Message(
            "прочитать запись профиля «{value}»",
            "прочитати запис профілю «{value}»",
            "read the profile entry “{value}”",
        ),
        "key",
    ),
    "profile_list_keys": (
        Message("показать записи профиля", "показати записи профілю", "list the profile entries"),
        None,
    ),
    "profile_save_about_me": (
        Message("сохранить рассказ о себе", "зберегти розповідь про себе", "save what you said about yourself"),
        None,
    ),
    "profile_set": (Message("запомнить «{value}»", "запам'ятати «{value}»", "remember “{value}”"), "key"),
    "read_docx_text": (
        Message("прочитать документ «{value}»", "прочитати документ «{value}»", "read the document “{value}”"),
        "path",
    ),
    "read_xlsx_sheet": (
        Message("прочитать таблицу «{value}»", "прочитати таблицю «{value}»", "read the spreadsheet “{value}”"),
        "path",
    ),
    "run_task_plan": (
        Message("выполнить составную задачу", "виконати складене завдання", "run a multi-step task"),
        None,
    ),
    "spotify_next": (Message("следующий трек в Spotify", "наступний трек у Spotify", "next track in Spotify"), None),
    "spotify_previous": (
        Message("предыдущий трек в Spotify", "попередній трек у Spotify", "previous track in Spotify"),
        None,
    ),
    "spotify_now_playing": (
        Message("узнать, что играет в Spotify", "дізнатися, що грає у Spotify", "check what Spotify is playing"),
        None,
    ),
    "spotify_pause": (Message("поставить Spotify на паузу", "поставити Spotify на паузу", "pause Spotify"), None),
    "spotify_resume": (Message("продолжить Spotify", "продовжити Spotify", "resume Spotify"), None),
    "spotify_search_and_play": (
        Message("включить «{value}» в Spotify", "увімкнути «{value}» у Spotify", "play “{value}” in Spotify"),
        "query",
    ),
    "spotify_set_volume": (
        Message("громкость Spotify {value}%", "гучність Spotify {value}%", "Spotify volume {value}%"),
        "percent",
    ),
    "start_board_game": (Message("начать настольную игру", "почати настільну гру", "start a board game"), None),
    "toggle_stopwatch": (
        Message(
            "запустить или остановить секундомер", "запустити або зупинити секундомір", "start or stop the stopwatch"
        ),
        None,
    ),
    "toggle_timer": (
        Message("включить или отменить таймер", "увімкнути або скасувати таймер", "set or cancel the timer"),
        None,
    ),
    "transcribe_recording": (
        Message("расшифровать запись «{value}»", "розшифрувати запис «{value}»", "transcribe the recording “{value}”"),
        "path",
    ),
    "ui_action": (
        Message("сделать в окне: «{value}»", "зробити у вікні: «{value}»", "do in the window: “{value}”"),
        "raw_text",
    ),
    "web_search": (
        Message("найти в Google «{value}»", "знайти в Google «{value}»", "search Google for “{value}”"),
        "query",
    ),
    "word_command": (Message("действие в документе", "дія в документі", "an action in the document"), None),
    "wordpress_discard_fix": (
        Message("удалить исправление «{value}»", "видалити виправлення «{value}»", "delete the fix “{value}”"),
        "filename",
    ),
    "wordpress_generate_fix": (
        Message(
            "подготовить исправление для WordPress", "підготувати виправлення для WordPress", "prepare a WordPress fix"
        ),
        None,
    ),
    "wordpress_get_fix_code": (
        Message(
            "показать код исправления «{value}»",
            "показати код виправлення «{value}»",
            "show the code of the fix “{value}”",
        ),
        "filename",
    ),
    "wordpress_list_fixes": (
        Message("показать исправления для WordPress", "показати виправлення для WordPress", "show the WordPress fixes"),
        None,
    ),
    "wordpress_review_fix": (
        Message(
            "отметить исправление «{value}» проверенным",
            "позначити виправлення «{value}» перевіреним",
            "mark the fix “{value}” as reviewed",
        ),
        "filename",
    ),
    "youtube_next": (Message("следующее видео на YouTube", "наступне відео на YouTube", "next video on YouTube"), None),
    "youtube_pause": (Message("поставить YouTube на паузу", "поставити YouTube на паузу", "pause YouTube"), None),
    "youtube_resume": (Message("продолжить видео на YouTube", "продовжити відео на YouTube", "resume YouTube"), None),
    "youtube_search_and_play": (
        Message("включить «{value}» на YouTube", "увімкнути «{value}» на YouTube", "play “{value}” on YouTube"),
        "query",
    ),
    "youtube_seek": (
        Message("перемотать видео на YouTube", "перемотати відео на YouTube", "seek the YouTube video"),
        None,
    ),
    "youtube_set_speed": (
        Message(
            "изменить скорость видео на YouTube", "змінити швидкість відео на YouTube", "change the YouTube video speed"
        ),
        None,
    ),
    "youtube_set_volume": (
        Message("громкость YouTube {value}%", "гучність YouTube {value}%", "YouTube volume {value}%"),
        "percent",
    ),
}


_DIRECTIONS: dict[str, tuple[Message, Message]] = {
    "change_volume": (
        Message("сделать громче", "зробити гучніше", "turn the volume up"),
        Message("сделать тише", "зробити тихіше", "turn the volume down"),
    ),
    "change_brightness": (
        Message("сделать экран ярче", "зробити екран яскравішим", "make the screen brighter"),
        Message("сделать экран темнее", "зробити екран темнішим", "make the screen dimmer"),
    ),
}


def _direction(command: str, params: Mapping[str, Any]) -> Message | None:
    up_and_down = _DIRECTIONS.get(command)
    try:
        delta = float(str(params.get("delta_percent", "")).rstrip("%"))
    except ValueError:
        return None
    return up_and_down[0 if delta > 0 else 1] if up_and_down is not None and delta else None


def lacks_value(command: str, params: Mapping[str, Any]) -> bool:
    """Whether the parameter that says what to act on is missing."""
    key = _STEP_NAMES[command][1] if command in _STEP_NAMES else None
    return key is not None and not str(params.get(key) or "").strip()


def step_name(command: str, params: Mapping[str, Any], language: str) -> str:
    """What a plan step does, in plain words; the command's own name when it
    has none or the parameter to show is missing."""
    direction = _direction(command, params)
    if direction is not None:
        return t(direction, language)
    known = _STEP_NAMES.get(command)
    if known is None:
        return command.replace("_", " ")
    message, key = known
    if key is None:
        return t(message, language)
    value = str(params.get(key) or "").strip()
    return t(message, language, value=value) if value else command.replace("_", " ")
