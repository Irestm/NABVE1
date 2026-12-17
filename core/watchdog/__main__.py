from __future__ import annotations

from core.logger import use_own_log_file
from core.watchdog.supervisor import Supervisor


def main() -> None:
    use_own_log_file("watchdog")
    Supervisor().run()


if __name__ == "__main__":
    main()
