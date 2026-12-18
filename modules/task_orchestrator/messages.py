from __future__ import annotations

from core.i18n import Message

ALL_DONE = Message("Готово, всё выполнено.", "Готово, усе виконано.", "Done, everything is completed.")
PARTLY_DONE = Message(
    "Не всё выполнилось: {reason}", "Не все виконалося: {reason}", "Not everything was completed: {reason}"
)
STEP_NEEDS_CONFIRMATION = Message(
    "План остановлен перед шагом «{command}»: его нужно подтвердить отдельно.",
    "План зупинено перед кроком «{command}»: його треба підтвердити окремо.",
    "The plan stopped before the “{command}” step: it has to be confirmed separately.",
)
CONFIRM_STEP = Message(
    "Следующий шаг плана — «{command}». Выполнить? Скажите «да» или «нет».",
    "Наступний крок плану — «{command}». Виконати? Скажіть «так» або «ні».",
    "The next step of the plan is “{command}”. Run it? Say yes or no.",
)
STEP_DECLINED = Message(
    "Хорошо, этот шаг и остаток плана не выполняю.",
    "Добре, цей крок і решту плану не виконую.",
    "OK, I won't run this step or the rest of the plan.",
)
