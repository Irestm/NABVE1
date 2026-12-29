from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field

FontFamily = Literal["sans", "serif", "mono"]
Pointers = Literal["none", "left", "right", "both", "bar"]
AtEnd = Literal["stop", "loop"]
Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
KeyCombo = Annotated[str, Field(max_length=60)]


class PrompterKeys(BaseModel):
    toggle: KeyCombo
    faster: KeyCombo
    slower: KeyCombo
    reverse: KeyCombo
    fast_forward: KeyCombo
    rewind: KeyCombo
    page_forward: KeyCombo
    page_back: KeyCombo
    next_marker: KeyCombo
    previous_marker: KeyCombo
    restart: KeyCombo
    fullscreen: KeyCombo


class PrompterSettings(BaseModel):
    font_family: FontFamily
    font_size: float = Field(ge=2, le=20)
    line_height: float = Field(ge=1, le=2.5)
    letter_spacing: float = Field(ge=0, le=0.3)
    word_spacing: float = Field(ge=0, le=1)
    text_width: int = Field(ge=30, le=100)
    text_color: Color
    background_color: Color
    background_opacity: int = Field(ge=0, le=100)
    reading_line: int = Field(ge=5, le=95)
    pointers: Pointers
    pointer_color: Color
    focus_fade: bool
    mirror_horizontal: bool
    mirror_vertical: bool
    velocity: int = Field(ge=0, le=20)
    base_speed: float = Field(ge=0.1, le=5)
    curve: float = Field(ge=0.5, le=2)
    countdown_enabled: bool
    countdown_seconds: int = Field(ge=1, le=60)
    at_end: AtEnd
    loop_delay: int = Field(ge=0, le=60)
    show_timer: bool
    always_on_top: bool
    fullscreen: bool
    keys: PrompterKeys


DEFAULT_SETTINGS: PrompterSettings = PrompterSettings(
    font_family="sans",
    font_size=6,
    line_height=1.35,
    letter_spacing=0,
    word_spacing=0,
    text_width=80,
    text_color="#ffffff",
    background_color="#0c0c0c",
    background_opacity=100,
    reading_line=35,
    pointers="both",
    pointer_color="#4db1ff",
    focus_fade=True,
    mirror_horizontal=False,
    mirror_vertical=False,
    velocity=3,
    base_speed=1,
    curve=1.2,
    countdown_enabled=True,
    countdown_seconds=3,
    at_end="stop",
    loop_delay=3,
    show_timer=True,
    always_on_top=True,
    fullscreen=True,
    keys=PrompterKeys(
        toggle="Space",
        faster="ArrowDown",
        slower="ArrowUp",
        reverse="KeyI",
        fast_forward="KeyF",
        rewind="KeyR",
        page_forward="PageDown",
        page_back="PageUp",
        next_marker="Ctrl+PageDown",
        previous_marker="Ctrl+PageUp",
        restart="Home",
        fullscreen="F11",
    ),
)
