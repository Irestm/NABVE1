from __future__ import annotations

from dataclasses import dataclass

ACTIONS = ("click", "type_text", "press_key")


@dataclass(frozen=True)
class UIElement:
    """One interactive element from the active application's accessibility
    tree, already filtered down to something worth offering the grounding
    model as a click target — see atspi_adapter.py."""

    index: int
    role: str
    name: str
    bbox: tuple[int, int, int, int]


@dataclass(frozen=True)
class UIStep:
    """One resolved action to execute. `element` is set only for "click";
    `text`/`key` only for "type_text"/"press_key" respectively — enforced by
    grounding._parse_grounding, not by this dataclass itself."""

    action: str
    element: UIElement | None = None
    text: str | None = None
    key: str | None = None
