from __future__ import annotations

from collections.abc import Sequence

from modules.quick_panel.domain import Pin
from modules.quick_panel.uow import QuickPanelUnitOfWork


def list_pins() -> list[Pin]:
    with QuickPanelUnitOfWork() as uow:
        return uow.pins.list_all()


def save_pins(pins: Sequence[Pin]) -> list[Pin]:
    by_id: dict[str, Pin] = {}
    for pin in pins:
        by_id.setdefault(pin.id, pin)
    unique = list(by_id.values())
    with QuickPanelUnitOfWork() as uow:
        uow.pins.replace_all(unique)
        uow.commit()
    return unique
