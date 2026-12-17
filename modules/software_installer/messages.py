from __future__ import annotations

from core.i18n import Message

MANUAL_HINT = Message(
    "Запусти установщик вручную и скажи «нажми далее» / «нажми установить» — помогу пройти мастер.",
    "Запусти інсталятор вручну і скажи «натисни далі» / «натисни встановити» — допоможу пройти майстер.",
    "Start the installer yourself and say “click next” or “click install”, and I'll help you through it.",
)
UNKNOWN_APP = Message(
    "Не знаю, как поставить «{app}». {hint}",
    "Не знаю, як встановити «{app}». {hint}",
    "I don't know how to install “{app}”. {hint}",
)
NO_PACKAGE_MANAGER = Message(
    "«{app}» знаю, но на этой системе нет подходящего пакетного менеджера "
    "(нужен apt/dnf/pacman, flatpak, snap или winget). {hint}",
    "«{app}» знаю, але в цій системі немає відповідного пакетного менеджера "
    "(потрібен apt/dnf/pacman, flatpak, snap або winget). {hint}",
    "I know “{app}”, but this system has no suitable package manager "
    "(apt/dnf/pacman, flatpak, snap or winget is needed). {hint}",
)
INSTALLING = Message(
    "Устанавливаю «{app}» через {backend} в фоне — скажу, когда закончу.",
    "Встановлюю «{app}» через {backend} у фоні — скажу, коли закінчу.",
    "Installing “{app}” with {backend} in the background. I'll tell you when it's done.",
)
TIMED_OUT = Message(
    "Установка «{app}» не завершилась за отведённое время.",
    "Встановлення «{app}» не завершилося за відведений час.",
    "Installing “{app}” did not finish in time.",
)
DID_NOT_START = Message(
    "Не удалось запустить установку «{app}»: {error}.",
    "Не вдалося запустити встановлення «{app}»: {error}.",
    "Could not start installing “{app}”: {error}.",
)
INSTALLED = Message(
    "«{app}» установлен ({backend}).", "«{app}» встановлено ({backend}).", "“{app}” is installed ({backend})."
)
FAILED = Message(
    "Не удалось установить «{app}»: {error}",
    "Не вдалося встановити «{app}»: {error}",
    "Could not install “{app}”: {error}",
)
UNKNOWN_ERROR = Message("неизвестная ошибка", "невідома помилка", "unknown error")
BUTTONS: dict[str, Message] = {
    "next": Message("Далее", "Далі", "Next"),
    "install": Message("Установить", "Встановити", "Install"),
    "finish": Message("Готово", "Готово", "Finish"),
    "accept": Message("Принять", "Прийняти", "Accept"),
}
BUTTON_PRESSED = Message(
    "Нажал «{button}» в установщике.", "Натиснув «{button}» в інсталяторі.", "Clicked “{button}” in the installer."
)
