from __future__ import annotations

from dataclasses import dataclass

from core.i18n import plural, t
from modules.weather import messages as msg

WHEN_TODAY = "today"
WHEN_TOMORROW = "tomorrow"
WHEN_DAY_AFTER_TOMORROW = "day_after_tomorrow"
WHEN_YESTERDAY = "yesterday"
WHEN_DAY_BEFORE_YESTERDAY = "day_before_yesterday"

_NAMED_DAY_OFFSETS: dict[str, int] = {
    WHEN_TODAY: 0,
    WHEN_TOMORROW: 1,
    WHEN_DAY_AFTER_TOMORROW: 2,
    WHEN_YESTERDAY: -1,
    WHEN_DAY_BEFORE_YESTERDAY: -2,
}

MIN_DAY_OFFSET = -7
MAX_DAY_OFFSET = 7


def resolve_day_offset(when: str | None) -> int:
    """Resolves a `when` value — one of the named keywords above, or a
    signed-integer string ("-3", "5") for an arbitrary day within the
    supported window — to a day offset from today (0), clamped to
    [MIN_DAY_OFFSET, MAX_DAY_OFFSET]. Raises WeatherLookupError-worthy
    ValueError for anything else (an unrecognized word like "next_week")
    rather than silently guessing "today" for it — the caller decides how
    to surface that.

    Clamping (not raising) for an in-range-but-out-of-bounds integer is
    deliberate: asking for 10 days ago and getting the 7-days-ago forecast
    back, clearly labeled as such (see day_offset_label), is a reasonable
    approximation; a bare error for a perfectly well-formed request is not
    friendlier just because the number was a bit too big."""
    if not when:
        return 0
    if when in _NAMED_DAY_OFFSETS:
        return _NAMED_DAY_OFFSETS[when]
    offset = int(when)
    return max(MIN_DAY_OFFSET, min(MAX_DAY_OFFSET, offset))


def day_offset_label(offset: int) -> str:
    """Human phrasing for a resolved day offset — the same five named cases
    read naturally as fixed words; anything further out (still within
    [MIN_DAY_OFFSET, MAX_DAY_OFFSET]) is phrased as "через N дней"/"N дней
    назад" rather than needing a name for every possible day."""
    named = msg.NAMED_DAYS.get(offset)
    if named is not None:
        return t(named)
    count = abs(offset)
    return t(msg.DAYS_AHEAD if offset > 0 else msg.DAYS_AGO, count=count, days=plural(msg.DAYS, count))


def describe_weather_code(code: int) -> str:
    return t(msg.WEATHER_CODES.get(code, msg.UNKNOWN_WEATHER))


@dataclass(frozen=True)
class WeatherForecast:
    city: str
    when: int
    temperature_max_c: float
    temperature_min_c: float
    description: str
    wind_speed_max_kph: float | None = None

    def to_message(self) -> str:
        message = t(
            msg.FORECAST,
            city=self.city,
            when=day_offset_label(self.when),
            description=self.description,
            low=f"{self.temperature_min_c:.0f}",
            high=f"{self.temperature_max_c:.0f}",
        )
        if self.wind_speed_max_kph is not None:
            message += " " + t(msg.WIND, speed=f"{self.wind_speed_max_kph:.0f}")
        return message
