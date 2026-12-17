"""Writes the HTTP contract to frontend/openapi.json (or to the given path).

Importing the application runs database migrations, so it is pointed at a
throwaway directory first and the user's data is never opened."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        os.environ["ASSISTANT_DATA_DIR"] = os.path.join(directory, "data")
        os.environ["ASSISTANT_LOGS_DIR"] = os.path.join(directory, "logs")
        from core.api.contract import CONTRACT_PATH, render_contract
        from core.main import app

        target = Path(sys.argv[1]) if len(sys.argv) > 1 else CONTRACT_PATH
        target.write_text(render_contract(app), encoding="utf-8")


if __name__ == "__main__":
    main()
