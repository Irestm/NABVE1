from __future__ import annotations

from core.i18n import Message

ALREADY_ON = Message("Режим жестов уже включён.", "Режим жестів уже увімкнено.", "Gesture mode is already on.")
TURNING_ON = Message("Включаю режим жестов.", "Вмикаю режим жестів.", "Turning gesture mode on.")
TURNED_ON = Message("Режим жестов включён.", "Режим жестів увімкнено.", "Gesture mode is on.")
TURNED_OFF = Message("Режим жестов выключен.", "Режим жестів вимкнено.", "Gesture mode is off.")
ALREADY_OFF = Message("Режим жестов и так выключен.", "Режим жестів і так вимкнено.", "Gesture mode is already off.")
STOP_TIMED_OUT = Message(
    "Не удалось остановить режим жестов вовремя — попробуйте ещё раз.",
    "Не вдалося вчасно зупинити режим жестів — спробуйте ще раз.",
    "Gesture mode did not stop in time, please try again.",
)
TRAINING_OPENING = Message(
    "Открываю обучение. Следуйте подсказкам на экране.",
    "Відкриваю навчання. Дотримуйтеся підказок на екрані.",
    "Opening the training. Follow the hints on the screen.",
)
TRAINING_NOT_RUNNING = Message("Обучение не запущено.", "Навчання не запущено.", "The training is not running.")
TRAINING_CLOSING = Message("Закрываю обучение.", "Закриваю навчання.", "Closing the training.")
TRAINING_PASSED = Message(
    "Молодец! Обучение пройдено, управление подстроено под вас.",
    "Молодець! Навчання пройдено, керування налаштовано під вас.",
    "Well done! The training is complete and the controls are tuned to you.",
)
TRAINING_DONE = Message("Обучение завершено.", "Навчання завершено.", "Training finished.")
CALIBRATION_CANCELLED = Message("Калибровка отменена.", "Калібрування скасовано.", "Calibration cancelled.")
DID_NOT_START = Message(
    "Не удалось включить режим жестов: {error}",
    "Не вдалося увімкнути режим жестів: {error}",
    "Could not turn gesture mode on: {error}",
)
STOPPED = Message(
    "Режим жестов остановлен: {error}.", "Режим жестів зупинено: {error}.", "Gesture mode stopped: {error}."
)
CRASHED = Message(
    "Режим жестов остановлен из-за ошибки.",
    "Режим жестів зупинено через помилку.",
    "Gesture mode stopped because of an error.",
)
HAND_LOST = Message(
    "Камера потеряла руку. Раскройте ладонь перед камерой.",
    "Камера загубила руку. Розкрийте долоню перед камерою.",
    "The camera lost your hand. Open your palm in front of it.",
)
TRAINING_HINT = Message(
    "Обучение. Следуйте подсказкам на экране.",
    "Навчання. Дотримуйтеся підказок на екрані.",
    "Training. Follow the hints on the screen.",
)
TRAINING_TOO_DARK = Message(
    "Обучение прервано: слишком темно, добавьте света и повторите.",
    "Навчання перервано: надто темно, додайте світла і повторіть.",
    "The training was stopped: it is too dark. Add some light and try again.",
)
CAMERA_NO_FRAMES = Message(
    "камера открылась, но не отдаёт кадры — вероятно занята другим приложением (Zoom, OBS, браузер)",
    "камера відкрилася, але не віддає кадри — ймовірно, зайнята іншою програмою (Zoom, OBS, браузер)",
    "the camera opened but gives no picture, probably because another app is using it (Zoom, OBS, a browser)",
)
CAMERA_DISCONNECTED = Message(
    "камера отключилась и не переоткрывается",
    "камера від'єдналася і не відкривається знову",
    "the camera disconnected and cannot be reopened",
)
NEEDS_X11 = Message(
    "Режим жестов управляет системным курсором через X11, а текущий сеанс — "
    "Wayland или без DISPLAY ({error}). На экране входа выберите «Ubuntu on Xorg» и повторите.",
    "Режим жестів керує системним курсором через X11, а поточний сеанс — "
    "Wayland або без DISPLAY ({error}). На екрані входу виберіть «Ubuntu on Xorg» і повторіть.",
    "Gesture mode moves the system cursor through X11, but this session is "
    "Wayland or has no DISPLAY ({error}). Choose “Ubuntu on Xorg” on the sign-in screen and try again.",
)
CURSOR_UNAVAILABLE = Message(
    "Не удалось инициализировать управление курсором: {error}",
    "Не вдалося ініціалізувати керування курсором: {error}",
    "Could not set up cursor control: {error}",
)
