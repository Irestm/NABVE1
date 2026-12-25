from __future__ import annotations

from collections.abc import Callable

AppStateSetter = Callable[[str, object], None]
