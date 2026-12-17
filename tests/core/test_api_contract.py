from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from core.api.contract import CONTRACT_PATH, build_contract, render_contract
from core.main import app


class _Filter(BaseModel):
    title: str
    limit: int = 10


class _Item(BaseModel):
    """Docstring that must not reach the contract."""

    title: str
    note: str | None = None
    kind: Literal["a", "b"] = "a"


class _Page(BaseModel):
    items: list[_Item] = []


def _sample_app() -> FastAPI:
    sample = FastAPI()

    @sample.post("/items", response_model=_Page, summary="Reworded often")
    async def items(body: _Filter) -> _Page:
        return _Page()

    return sample


def test_committed_contract_matches_the_backend() -> None:
    assert CONTRACT_PATH.read_text(encoding="utf-8") == render_contract(app), (
        "frontend/openapi.json is stale: run `npm run gen:api` in frontend/"
    )


def test_response_fields_with_defaults_are_always_present() -> None:
    schemas = build_contract(_sample_app())["components"]["schemas"]
    assert schemas["_Item"]["required"] == ["title", "note", "kind"]
    assert schemas["_Page"]["required"] == ["items"]


def test_request_fields_with_defaults_stay_optional() -> None:
    schemas = build_contract(_sample_app())["components"]["schemas"]
    assert schemas["_Filter"]["required"] == ["title"]


def test_texts_are_dropped_but_a_field_called_title_is_kept() -> None:
    contract = build_contract(_sample_app())
    item = contract["components"]["schemas"]["_Item"]
    assert "description" not in item
    assert item["properties"]["title"] == {"type": "string"}
    assert "summary" not in contract["paths"]["/items"]["post"]


def test_dump_never_opens_the_configured_data_directory(tmp_path: Path) -> None:
    data_dir = tmp_path / "user-data"
    target = tmp_path / "openapi.json"
    subprocess.run(
        [sys.executable, "scripts/dump_openapi.py", str(target)],
        cwd=CONTRACT_PATH.parents[1],
        env={**os.environ, "ASSISTANT_DATA_DIR": str(data_dir), "ASSISTANT_LOGS_DIR": str(tmp_path / "user-logs")},
        check=True,
        capture_output=True,
        timeout=120,
    )
    assert target.read_text(encoding="utf-8") == render_contract(app)
    assert not data_dir.exists()
