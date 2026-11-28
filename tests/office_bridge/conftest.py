from __future__ import annotations

import sys
from pathlib import Path

_OFFICE_BRIDGE_DIR = Path(__file__).resolve().parent.parent.parent / "office_bridge"
if str(_OFFICE_BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(_OFFICE_BRIDGE_DIR))
