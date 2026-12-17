"""The HTTP contract the frontend types are generated from.

scripts/dump_openapi.py writes it to frontend/openapi.json without starting a
server; `npm run gen:api` in frontend/ does that and then regenerates
frontend/src/api/generated.ts."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from fastapi import FastAPI

CONTRACT_PATH = Path(__file__).resolve().parents[2] / "frontend" / "openapi.json"
_REF_PREFIX = "#/components/schemas/"
_TEXT_KEYS = ("description", "summary", "title")


def _referenced(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith(_REF_PREFIX):
            yield ref.removeprefix(_REF_PREFIX)
        for value in node.values():
            yield from _referenced(value)
    elif isinstance(node, list):
        for value in node:
            yield from _referenced(value)


def _reachable(node: Any, schemas: dict[str, Any]) -> set[str]:
    seen: set[str] = set()
    queue = list(_referenced(node))
    while queue:
        name = queue.pop()
        if name not in seen:
            seen.add(name)
            queue.extend(_referenced(schemas[name]))
    return seen


def _without_texts(node: Any) -> Any:
    """Docstrings and titles are dropped so that rewording one does not make
    the committed contract stale. A non-string value under the same key is a
    real field called "title", not a label."""
    if isinstance(node, dict):
        return {
            key: _without_texts(value)
            for key, value in node.items()
            if not (key in _TEXT_KEYS and isinstance(value, str))
        }
    if isinstance(node, list):
        return [_without_texts(value) for value in node]
    return node


def build_contract(app: FastAPI) -> dict[str, Any]:
    """FastAPI always sends every field of a response model, so a default makes
    a field optional only in models that are sent to the backend."""
    document: dict[str, Any] = json.loads(json.dumps(app.openapi()))
    schemas: dict[str, Any] = document["components"]["schemas"]
    operations = [operation for path in document["paths"].values() for operation in path.values()]
    sent = _reachable([[item.get("requestBody"), item.get("parameters")] for item in operations], schemas)
    received = _reachable([item["responses"] for item in operations], schemas)
    for name in received - sent:
        properties = schemas[name].get("properties")
        if properties and name not in ("HTTPValidationError", "ValidationError"):
            schemas[name]["required"] = list(properties)
    contract: dict[str, Any] = _without_texts(document)
    contract["info"] = {"title": "NABVE1", "version": "1"}
    return contract


def render_contract(app: FastAPI) -> str:
    return json.dumps(build_contract(app), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
