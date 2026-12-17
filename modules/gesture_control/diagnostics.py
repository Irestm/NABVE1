from __future__ import annotations

from dataclasses import dataclass, field

from core.logger import get_logger
from modules.gesture_control.config import (
    CLICK_USE_HULL,
    FIST_FALLBACK_RATIO,
    GESTURE_DIAG,
    MOVE_FINGER_RATIO,
)
from modules.gesture_control.signals import HandSignals

logger = get_logger(__name__)

_REPORT_INTERVAL_S = 2.0


def _range(values: list[float], fmt: str = ".3f") -> str:
    if not values:
        return "n/a"
    return f"{min(values):{fmt}}..{max(values):{fmt}} (avg {sum(values) / len(values):{fmt}})"


@dataclass
class _Window:
    """What was measured since the last report."""

    ticks: int = 0
    signals: list[HandSignals] = field(default_factory=list)
    points: list[tuple[float, float]] = field(default_factory=list)
    steps: list[float] = field(default_factory=list)
    travel: float = 0.0
    clamped: int = 0
    moved: int = 0
    mouse_overrides: int = 0
    clutch: int = 0
    scrolling: int = 0
    open_palm: int = 0
    before_click: int = 0
    click_freeze: int = 0


@dataclass(frozen=True)
class DiagnosticsContext:
    """The current settings and state printed next to the measurements."""

    cursor_pos: tuple[int, int]
    screen_size: tuple[int, int]
    max_step_px: float
    bounds: tuple[float, float, float, float]
    bones_ready: bool
    click_engage: float
    click_release: float


class GestureDiagnostics:
    """A summary of the last two seconds in the log, for tuning thresholds
    on a real hand. Off with NABVE_GESTURE_DIAG=false."""

    def __init__(self, now: float) -> None:
        self._since = now
        self._window = _Window()

    def is_due(self, now: float) -> bool:
        return GESTURE_DIAG and now - self._since >= _REPORT_INTERVAL_S

    def record_signals(self, signals: HandSignals) -> None:
        if GESTURE_DIAG:
            self._window.signals.append(signals)

    def record_mouse_override(self) -> None:
        self._window.mouse_overrides += 1

    def record_step(self, distance: float, *, clamped: bool, moved: bool) -> None:
        if not GESTURE_DIAG:
            return
        window = self._window
        window.steps.append(distance)
        window.clamped += clamped
        if moved:
            window.moved += 1
            window.travel += distance

    def record_tick(
        self,
        point: tuple[float, float],
        *,
        open_palm: bool,
        clutch: bool,
        scrolling: bool,
        before_click: bool,
        click_freeze: bool,
    ) -> None:
        if not GESTURE_DIAG:
            return
        window = self._window
        window.ticks += 1
        window.points.append(point)
        window.open_palm += open_palm
        window.clutch += clutch
        window.scrolling += scrolling
        window.before_click += before_click
        window.click_freeze += click_freeze

    def report(self, now: float, context: DiagnosticsContext) -> None:
        window = self._window
        elapsed = now - self._since
        ticks = max(window.ticks, 1)
        x, y = context.cursor_pos
        width, height = context.screen_size
        logger.info(
            "Gesture cursor: at (%d,%d) on %dx%d | edge-dist L=%d R=%d T=%d B=%d | "
            "travelled %d px over %.1fs | step %s | clamp hit %d/%d (cap %d px)",
            x,
            y,
            width,
            height,
            x,
            width - x,
            y,
            height - y,
            int(window.travel),
            elapsed,
            _range(window.steps, ".0f"),
            window.clamped,
            window.ticks,
            int(context.max_step_px),
        )
        logger.info(
            "Gesture hand: tip x %s y %s | zone x[%.2f-%.2f] y[%.2f-%.2f] | "
            "ticks: moved %d%% clutch %d%% scroll %d%% openpalm %d%% "
            "preclick %d%% clickfreeze %d%% | phys-yield %d | bones %s",
            _range([point[0] for point in window.points]),
            _range([point[1] for point in window.points]),
            *context.bounds,
            100 * window.moved // ticks,
            100 * window.clutch // ticks,
            100 * window.scrolling // ticks,
            100 * window.open_palm // ticks,
            100 * window.before_click // ticks,
            100 * window.click_freeze // ticks,
            window.mouse_overrides,
            "ready" if context.bones_ready else "scanning",
        )
        logger.info(
            "Gesture click-signals: fist* %s (L-click eng<=%.2f rel>=%.2f, "
            "👍 fb<=%.2f) | gap %s | hull %s (%s) | straight idx %s mid %s "
            "(pt>%.2f) ring %s pinky %s",
            _range([signals.fist for signals in window.signals]),
            context.click_engage,
            context.click_release,
            FIST_FALLBACK_RATIO,
            _range([signals.index_middle_gap for signals in window.signals]),
            _range([signals.hull for signals in window.signals]),
            "on" if CLICK_USE_HULL else "off",
            _range([signals.index for signals in window.signals]),
            _range([signals.middle for signals in window.signals]),
            MOVE_FINGER_RATIO,
            _range([signals.ring for signals in window.signals]),
            _range([signals.pinky for signals in window.signals]),
        )
        self._since = now
        self._window = _Window()
