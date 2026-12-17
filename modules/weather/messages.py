from __future__ import annotations

from core.i18n import Message, Plural

NAMED_DAYS: dict[int, Message] = {
    0: Message("сегодня", "сьогодні", "today"),
    1: Message("завтра", "завтра", "tomorrow"),
    2: Message("послезавтра", "післязавтра", "the day after tomorrow"),
    -1: Message("вчера", "вчора", "yesterday"),
    -2: Message("позавчера", "позавчора", "the day before yesterday"),
}
DAYS = Plural(("день", "дня", "дней"), ("день", "дні", "днів"), ("day", "days"))
DAYS_AHEAD = Message("через {count} {days}", "через {count} {days}", "in {count} {days}")
DAYS_AGO = Message("{count} {days} назад", "{count} {days} тому", "{count} {days} ago")
UNKNOWN_WEATHER = Message("неопределённая погода", "невизначена погода", "unclear weather")
WEATHER_CODES: dict[int, Message] = {
    0: Message("ясно", "ясно", "clear"),
    1: Message("малооблачно", "малохмарно", "mostly clear"),
    2: Message("переменная облачность", "мінлива хмарність", "partly cloudy"),
    3: Message("пасмурно", "похмуро", "overcast"),
    45: Message("туман", "туман", "fog"),
    48: Message("туман с изморозью", "туман із памороззю", "freezing fog"),
    51: Message("лёгкая морось", "легка мряка", "light drizzle"),
    53: Message("морось", "мряка", "drizzle"),
    55: Message("сильная морось", "сильна мряка", "heavy drizzle"),
    56: Message("лёгкая ледяная морось", "легка крижана мряка", "light freezing drizzle"),
    57: Message("сильная ледяная морось", "сильна крижана мряка", "heavy freezing drizzle"),
    61: Message("небольшой дождь", "невеликий дощ", "light rain"),
    63: Message("дождь", "дощ", "rain"),
    65: Message("сильный дождь", "сильний дощ", "heavy rain"),
    66: Message("лёгкий ледяной дождь", "легкий крижаний дощ", "light freezing rain"),
    67: Message("сильный ледяной дождь", "сильний крижаний дощ", "heavy freezing rain"),
    71: Message("небольшой снег", "невеликий сніг", "light snow"),
    73: Message("снег", "сніг", "snow"),
    75: Message("сильный снегопад", "сильний снігопад", "heavy snow"),
    77: Message("снежные зёрна", "сніжні зерна", "snow grains"),
    80: Message("небольшой ливень", "невелика злива", "light showers"),
    81: Message("ливень", "злива", "showers"),
    82: Message("сильный ливень", "сильна злива", "heavy showers"),
    85: Message("небольшой снегопад", "невеликий снігопад", "light snow showers"),
    86: Message("сильный снегопад", "сильний снігопад", "heavy snow showers"),
    95: Message("гроза", "гроза", "thunderstorm"),
    96: Message("гроза с небольшим градом", "гроза з невеликим градом", "thunderstorm with light hail"),
    99: Message("гроза с сильным градом", "гроза з сильним градом", "thunderstorm with heavy hail"),
}
FORECAST = Message(
    "Погода в городе {city} {when}: {description}, температура от {low} до {high} градусов.",
    "Погода в місті {city} {when}: {description}, температура від {low} до {high} градусів.",
    "Weather in {city} {when}: {description}, from {low} to {high} degrees.",
)
WIND = Message(
    "Ветер до {speed} километров в час.",
    "Вітер до {speed} кілометрів на годину.",
    "Wind up to {speed} kilometers per hour.",
)
