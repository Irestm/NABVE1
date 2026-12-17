from __future__ import annotations

from core.i18n import Message, Plural
from modules.board_games.domain import GameKind

GAME_NAMES: dict[GameKind, Message] = {
    GameKind.CHESS: Message("шахматы", "шахи", "chess"),
    GameKind.CHECKERS: Message("шашки", "шашки", "checkers"),
}
WHICH_GAME = Message(
    "Во что сыграем: в шахматы или в шашки?", "У що зіграємо: у шахи чи в шашки?", "Chess or checkers?"
)
STARTED = Message(
    "Начинаем партию в {game}. Вы ходите первым — назовите ваш ход.",
    "Починаємо партію в {game}. Ви ходите першим — назвіть ваш хід.",
    "Starting a game of {game}. You move first, so tell me your move.",
)
STARTED_IN_WINDOW = Message(
    "Партия в {game} начата — доска на вкладке «Ассистент».",
    "Партію в {game} розпочато — дошка на вкладці «Ассистент».",
    "A game of {game} has started. The board is on the «Ассистент» tab.",
)
YOUR_TURN = Message("Ваш ход.", "Ваш хід.", "Your move.")
YOU_PLAYED = Message("Вы сыграли {notation}.", "Ви зіграли {notation}.", "You played {notation}.")
ENGINE_MOVE = Message("Хожу: {notation}.", "Ходжу: {notation}.", "I play {notation}.")
CHECK = Message("Шах.", "Шах.", "Check.")
MOVE_NOT_UNDERSTOOD_MALE = Message(
    "Не понял, какой ход вы имеете в виду. Повторите, пожалуйста.",
    "Не зрозумів, який хід ви маєте на увазі. Повторіть, будь ласка.",
    "I didn't understand which move you mean. Please say it again.",
)
MOVE_NOT_UNDERSTOOD_FEMALE = Message(
    "Не поняла, какой ход вы имеете в виду. Повторите, пожалуйста.",
    "Не зрозуміла, який хід ви маєте на увазі. Повторіть, будь ласка.",
    "I didn't understand which move you mean. Please say it again.",
)
STOPPED = Message("Партия остановлена.", "Партію зупинено.", "The game is stopped.")
ONGOING = Message("Партия ещё не закончена.", "Партія ще не закінчена.", "The game is not over yet.")
PLAYER_WON = Message("Партия окончена. Вы выиграли!", "Партію закінчено. Ви виграли!", "The game is over. You won!")
ENGINE_WON = Message(
    "Партия окончена. Победа за мной.", "Партію закінчено. Перемога за мною.", "The game is over. I won."
)
DRAW = Message("Партия окончена. Ничья.", "Партію закінчено. Нічия.", "The game is over. It's a draw.")
BETTER_MOVE = Message(
    "На ходе {notation} лучше было бы сыграть {better}.",
    "На ході {notation} краще було б зіграти {better}.",
    "Instead of {notation}, {better} would have been better.",
)
FOUND_MALE = Message("нашёл", "знайшов", "found")
FOUND_FEMALE = Message("нашла", "знайшла", "found")
REVIEW_CLEAN = Message(
    "Разбор партии: ошибок не {found}, хорошая игра.",
    "Розбір партії: помилок не {found}, гарна гра.",
    "Game review: no mistakes {found}, well played.",
)
REVIEW_ONE = Message(
    "Разбор партии: {found} один ход, который можно было сыграть сильнее.",
    "Розбір партії: {found} один хід, який можна було зіграти сильніше.",
    "Game review: I {found} one move that could have been stronger.",
)
REVIEW_MANY = Message(
    "Разбор партии: {found} {count} {moves}, которые можно было сыграть сильнее.",
    "Розбір партії: {found} {count} {moves}, які можна було зіграти сильніше.",
    "Game review: I {found} {count} {moves} that could have been stronger.",
)
MOVES = Plural(("ход", "хода", "ходов"), ("хід", "ходи", "ходів"), ("move", "moves"))
