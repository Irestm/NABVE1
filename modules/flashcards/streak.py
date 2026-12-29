from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from core.i18n import Message, t

CYCLE = 10
RESET_AFTER = 4

StreakStatus = Literal["none", "active", "yellow", "red", "last_chance"]

STATUS_BY_MISSED: tuple[StreakStatus, ...] = ("active", "yellow", "red", "last_chance")

DAY_TEXTS: tuple[Message, ...] = (
    Message(
        "Первый шаг сделан! Каждая большая цель начинается с одного дня — и этот день уже ваш.",
        "Перший крок зроблено! Кожна велика мета починається з одного дня — і цей день уже ваш.",
        "The first step is done! Every big goal starts with one day, and this one is yours.",
    ),
    Message(
        "Второй день серии. Привычка рождается именно так: тихо, шаг за шагом, каждый день.",
        "Другий день серії. Звичка народжується саме так: тихо, крок за кроком, щодня.",
        "Day two of the streak. That is how a habit is born: quietly, step by step, every day.",
    ),
    Message(
        "Третий день! Память уже привыкает, что новые слова приходят регулярно.",
        "Третій день! Пам'ять уже звикає, що нові слова приходять регулярно.",
        "Day three! Your memory is getting used to regular new words.",
    ),
    Message(
        "Четвёртый день. Память любит регулярность больше, чем долгие марафоны, — вы на верном пути.",
        "Четвертий день. Пам'ять любить регулярність більше, ніж довгі марафони, — ви на правильному шляху.",
        "Day four. Memory prefers regularity to long marathons, so you are on the right track.",
    ),
    Message(
        "Пять дней — половина пути к награде! Это уже настоящий ритм обучения.",
        "П'ять днів — половина шляху до нагороди! Це вже справжній ритм навчання.",
        "Five days, halfway to the reward! This is a real study rhythm.",
    ),
    Message(
        "Шестой день. Слова, которые вы повторяете, постепенно становятся вашими навсегда.",
        "Шостий день. Слова, які ви повторюєте, поступово стають вашими назавжди.",
        "Day six. The words you repeat are gradually becoming yours for good.",
    ),
    Message(
        "Седьмой день — целая неделя обучения! Отличный повод гордиться собой.",
        "Сьомий день — цілий тиждень навчання! Чудовий привід пишатися собою.",
        "Day seven, a whole week of study! A great reason to be proud.",
    ),
    Message(
        "Восьмой день. Маленькие шаги каждый день складываются в большой результат.",
        "Восьмий день. Маленькі кроки щодня складаються у великий результат.",
        "Day eight. Small daily steps add up to a big result.",
    ),
    Message(
        "Девятый день — до награды один шаг. Завтра вас ждёт достижение!",
        "Дев'ятий день — до нагороди лише один крок. Завтра на вас чекає досягнення!",
        "Day nine, one step from the reward. An achievement awaits you tomorrow!",
    ),
)


@dataclass(frozen=True)
class Achievement:
    emoji: str
    name: Message
    text: Message


ACHIEVEMENTS: tuple[Achievement, ...] = (
    Achievement(
        "🌱",
        Message("Росток", "Паросток", "Sprout"),
        Message(
            "Первая десятка! Десять дней обучения — вы посадили зёрнышко знаний.",
            "Перша десятка! Десять днів навчання — ви посадили зернятко знань.",
            "The first ten! Ten days of study, and you have planted a seed of knowledge.",
        ),
    ),
    Achievement(
        "🌿",
        Message("Веточка", "Гілочка", "Twig"),
        Message(
            "Двадцать дней! Ваши знания пускают крепкие корни.",
            "Двадцять днів! Ваші знання пускають міцне коріння.",
            "Twenty days! Your knowledge is putting down strong roots.",
        ),
    ),
    Achievement(
        "🌳",
        Message("Дерево знаний", "Дерево знань", "Tree of knowledge"),
        Message(
            "Тридцать дней — из зёрнышка выросло целое дерево знаний.",
            "Тридцять днів — із зернятка виросло ціле дерево знань.",
            "Thirty days, and the seed has grown into a whole tree of knowledge.",
        ),
    ),
    Achievement(
        "🦉",
        Message("Мудрая сова", "Мудра сова", "Wise owl"),
        Message(
            "Сорок дней упорства. Мудрость приходит к тем, кто не останавливается.",
            "Сорок днів наполегливості. Мудрість приходить до тих, хто не зупиняється.",
            "Forty days of persistence. Wisdom comes to those who keep going.",
        ),
    ),
    Achievement(
        "🎓",
        Message("Выпускник", "Випускник", "Graduate"),
        Message(
            "Пятьдесят дней! Полсотни дней обучения — это уровень настоящего студента.",
            "П'ятдесят днів! Півсотні днів навчання — це рівень справжнього студента.",
            "Fifty days! That is the level of a real student.",
        ),
    ),
    Achievement(
        "🧠",
        Message("Тренированная память", "Тренована пам'ять", "Trained memory"),
        Message(
            "Шестьдесят дней. Ваша память тренируется, как спортсмен перед олимпиадой.",
            "Шістдесят днів. Ваша пам'ять тренується, як спортсмен перед олімпіадою.",
            "Sixty days. Your memory trains like an athlete before the Olympics.",
        ),
    ),
    Achievement(
        "🚀",
        Message("Ракета", "Ракета", "Rocket"),
        Message(
            "Семьдесят дней — вы набрали скорость, которую уже не остановить.",
            "Сімдесят днів — ви набрали швидкість, яку вже не зупинити.",
            "Seventy days, and there is no stopping you at this speed.",
        ),
    ),
    Achievement(
        "🏅",
        Message("Медалист", "Медаліст", "Medallist"),
        Message(
            "Восемьдесят дней упорного труда. Это уже настоящая медаль!",
            "Вісімдесят днів наполегливої праці. Це вже справжня медаль!",
            "Eighty days of hard work. That is a real medal!",
        ),
    ),
    Achievement(
        "🏆",
        Message("Чемпион", "Чемпіон", "Champion"),
        Message(
            "Девяносто дней! Почти сотня — вы настоящий чемпион обучения.",
            "Дев'яносто днів! Майже сотня — ви справжній чемпіон навчання.",
            "Ninety days! Almost a hundred, you are a true study champion.",
        ),
    ),
    Achievement(
        "👑",
        Message("Король знаний", "Король знань", "King of knowledge"),
        Message(
            "Сто дней! Королевский результат — сюда доходят единицы.",
            "Сто днів! Королівський результат — сюди доходять одиниці.",
            "A hundred days! A royal result that only a few reach.",
        ),
    ),
)
EXTRA_ACHIEVEMENT = Achievement(
    "💎",
    Message("Бриллиант", "Діамант", "Diamond"),
    Message(
        "Ещё одна десятка дней в вашей копилке — новый бриллиант в коллекцию!",
        "Ще одна десятка днів у вашій скарбничці — новий діамант до колекції!",
        "Another ten days in the bank, and a new diamond for your collection!",
    ),
)

STATUS_TEXTS: dict[StreakStatus, Message] = {
    "yellow": Message(
        "Вчера вы не занимались — серия сохранена. Вернитесь сегодня!",
        "Учора ви не займалися — серія збережена. Поверніться сьогодні!",
        "You did not study yesterday, but the streak is safe. Come back today!",
    ),
    "red": Message(
        "Уже два дня без занятий. Серия ещё цела, но пора возвращаться.",
        "Уже два дні без занять. Серія ще ціла, але час повертатися.",
        "Two days without studying. The streak is still alive, but it is time to return.",
    ),
    "last_chance": Message(
        "Три дня без занятий. Сегодня — последний шанс сохранить серию.",
        "Три дні без занять. Сьогодні — останній шанс зберегти серію.",
        "Three days without studying. Today is the last chance to save the streak.",
    ),
}
AFTER_RESET = Message(
    "Прошлая серия сгорела, но новая уже началась. Вперёд!",
    "Минула серія згоріла, але нова вже почалася. Вперед!",
    "The last streak burned out, but a new one has begun. Onwards!",
)


@dataclass(frozen=True)
class Streak:
    days: int
    status: StreakStatus
    filled: int
    achievements: tuple[str, ...]
    note: str | None


@dataclass(frozen=True)
class NewDay:
    days: int
    filled: int
    text: str
    after_reset: str | None
    achievement_emoji: str | None
    achievement_name: str | None


def missed_days(last_day: date | None, today: date) -> int:
    return 0 if last_day is None else max(0, (today - last_day).days - 1)


def achievement(cycle: int) -> Achievement:
    return ACHIEVEMENTS[cycle - 1] if cycle <= len(ACHIEVEMENTS) else EXTRA_ACHIEVEMENT


def cycle_day(days: int) -> int:
    return 0 if days <= 0 else (days - 1) % CYCLE + 1


def advance(days: int, last_day: date | None, today: date) -> tuple[int, bool, bool]:
    if last_day is not None and last_day >= today and days > 0:
        return days, False, False
    reset = days > 0 and missed_days(last_day, today) >= RESET_AFTER
    return (1 if reset or days <= 0 else days + 1), True, reset


def current(days: int, last_day: date | None, today: date) -> Streak:
    missed = missed_days(last_day, today)
    if days <= 0 or missed >= RESET_AFTER:
        return Streak(days=0, status="none", filled=0, achievements=(), note=None)
    status = STATUS_BY_MISSED[missed]
    note = STATUS_TEXTS.get(status)
    return Streak(
        days=days,
        status=status,
        filled=cycle_day(days),
        achievements=tuple(achievement(number).emoji for number in range(1, days // CYCLE + 1)),
        note=t(note) if note else None,
    )


def new_day(days: int, after_reset: bool) -> NewDay:
    earned = achievement(days // CYCLE) if days % CYCLE == 0 else None
    return NewDay(
        days=days,
        filled=cycle_day(days),
        text=t(earned.text if earned else DAY_TEXTS[cycle_day(days) - 1]),
        after_reset=t(AFTER_RESET) if after_reset else None,
        achievement_emoji=earned.emoji if earned else None,
        achievement_name=t(earned.name) if earned else None,
    )
