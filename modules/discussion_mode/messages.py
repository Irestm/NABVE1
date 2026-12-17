from __future__ import annotations

from core.i18n import Message

STARTING = Message(
    "Включаю режим дискуссии — слушаю вашу беседу.",
    "Вмикаю режим дискусії — слухаю вашу розмову.",
    "Turning discussion mode on. I'm listening to your conversation.",
)
ENDING = Message("Заканчиваю дискуссию.", "Закінчую дискусію.", "Ending the discussion.")
NO_CONTEXT = Message(
    "Пока не могу сформулировать мнение — не набралось контекста разговора.",
    "Поки не можу сформулювати думку — замало контексту розмови.",
    "I can't form an opinion yet, I haven't heard enough of the conversation.",
)
AI_UNREACHABLE = Message(
    "Не получилось связаться с ИИ, чтобы обдумать это. Попробуйте ещё раз.",
    "Не вдалося зв'язатися з ШІ, щоб обміркувати це. Спробуйте ще раз.",
    "I couldn't reach the AI to think this over. Please try again.",
)
