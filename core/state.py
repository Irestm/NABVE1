from __future__ import annotations

import threading

from core.models import AssistantState, UIVisibilityAction


class StateManager:
    def __init__(self) -> None:
        self._state: AssistantState = AssistantState.IDLE
        self._detail: str = ""
        self._lock = threading.Lock()
        self._ui_visibility_request: UIVisibilityAction | None = None
        self._image_request: str | None = None

    @property
    def state(self) -> AssistantState:
        with self._lock:
            return self._state

    @property
    def detail(self) -> str:
        with self._lock:
            return self._detail

    def set_state(self, state: AssistantState, detail: str = "") -> None:
        with self._lock:
            self._state = state
            self._detail = detail

    def request_ui_visibility(self, action: UIVisibilityAction) -> None:
        with self._lock:
            self._ui_visibility_request = action

    def consume_ui_visibility_request(self) -> UIVisibilityAction | None:
        with self._lock:
            action = self._ui_visibility_request
            self._ui_visibility_request = None
            return action

    def request_image(self, svg: str) -> None:
        """`svg` is a plain SVG string (what chess.svg.board()/
        draughts.svg.board() already return) — no base64 needed, JSON can
        carry text directly; the frontend is the one that turns it into a
        data: URI for an <img> tag."""
        with self._lock:
            self._image_request = svg

    def consume_image_request(self) -> str | None:
        with self._lock:
            svg = self._image_request
            self._image_request = None
            return svg


state_manager = StateManager()
