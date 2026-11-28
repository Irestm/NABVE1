from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any

PLUGIN_VARIABLE: str = "plugin"
_METADATA_FIELDS: tuple[str, ...] = ("name", "description", "trigger_patterns")


class PluginMetadataError(ValueError):
    pass


@dataclass(frozen=True)
class PluginMetadata:
    class_name: str
    name: str
    description: str
    trigger_patterns: list[str]


def _plugin_class_name(tree: ast.Module) -> str:
    class_name: str | None = None
    for node in tree.body:
        targets: list[ast.expr] = []
        value: ast.expr | None = None
        if isinstance(node, ast.Assign):
            targets, value = list(node.targets), node.value
        elif isinstance(node, ast.AnnAssign):
            targets, value = [node.target], node.value
        if not any(isinstance(target, ast.Name) and target.id == PLUGIN_VARIABLE for target in targets):
            continue
        if (
            not isinstance(value, ast.Call)
            or not isinstance(value.func, ast.Name)
            or value.args
            or value.keywords
        ):
            raise PluginMetadataError(f"'{PLUGIN_VARIABLE}' must be assigned as ClassName() with no arguments")
        class_name = value.func.id
    if class_name is None:
        raise PluginMetadataError(f"Plugin file does not define a module-level '{PLUGIN_VARIABLE}' instance")
    return class_name


def _find_class(tree: ast.Module, class_name: str) -> ast.ClassDef:
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            return node
    raise PluginMetadataError(f"Plugin class '{class_name}' is not defined at module level")


def _class_literals(class_node: ast.ClassDef) -> tuple[dict[str, Any], bool]:
    values: dict[str, Any] = {}
    has_execute: bool = False
    for node in class_node.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "execute":
            has_execute = True
            continue
        field: str | None = None
        value: ast.expr | None = None
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            field, value = node.targets[0].id, node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            field, value = node.target.id, node.value
        if field not in _METADATA_FIELDS or value is None:
            continue
        try:
            values[field] = ast.literal_eval(value)
        except (ValueError, SyntaxError) as exc:
            raise PluginMetadataError(f"'{field}' must be a literal value") from exc
    return values, has_execute


def read_plugin_metadata(source: str) -> PluginMetadata:
    try:
        tree: ast.Module = ast.parse(source)
    except SyntaxError as exc:
        raise PluginMetadataError(f"Plugin source does not parse: {exc}") from exc
    class_name: str = _plugin_class_name(tree)
    values, has_execute = _class_literals(_find_class(tree, class_name))
    if not has_execute:
        raise PluginMetadataError(f"Plugin class '{class_name}' does not define execute()")
    name: Any = values.get("name")
    if not isinstance(name, str) or not name:
        raise PluginMetadataError("'name' must be a non-empty string literal")
    description: Any = values.get("description", "")
    if not isinstance(description, str):
        raise PluginMetadataError("'description' must be a string literal")
    patterns: Any = values.get("trigger_patterns", [])
    if not isinstance(patterns, (list, tuple)) or not all(isinstance(item, str) for item in patterns):
        raise PluginMetadataError("'trigger_patterns' must be a list of string literals")
    return PluginMetadata(
        class_name=class_name, name=name, description=description, trigger_patterns=list(patterns)
    )
