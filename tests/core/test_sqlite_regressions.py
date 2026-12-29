from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from core.sqlite_connection import open_connection


def test_simultaneous_first_connections_do_not_fail(tmp_path: Path) -> None:
    def connect(path: Path) -> None:
        open_connection(path).close()

    with ThreadPoolExecutor(4) as pool:
        for number in range(150):
            list(pool.map(connect, [tmp_path / f"{number}.db"] * 4))
