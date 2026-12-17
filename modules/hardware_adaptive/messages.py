from __future__ import annotations

from core.i18n import Message

BATTERY_LOW = Message(
    "Батарея разряжена: осталось {percent} процентов",
    "Батарея розряджена: залишилося {percent} відсотків",
    "The battery is low: {percent} percent left",
)
DISK_LOW = Message(
    "Заканчивается место на диске: свободно {percent} процентов",
    "Закінчується місце на диску: вільно {percent} відсотків",
    "Disk space is running out: {percent} percent free",
)
