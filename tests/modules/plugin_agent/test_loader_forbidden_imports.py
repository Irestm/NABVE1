from __future__ import annotations

import pytest

from modules.plugin_agent.plugin_loader import find_forbidden_import


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("import keyring\n", "keyring"),
        ("import keyring.backends\n", "keyring.backends"),
        ("import keyring as kr\n", "keyring"),
        ("import os, keyring\n", "keyring"),
        ("from keyring import get_password\n", "keyring"),
        ("from keyring.errors import PasswordDeleteError\n", "keyring.errors"),
        ("import modules.password_manager\n", "modules.password_manager"),
        ("import modules.password_manager.manager as pm\n", "modules.password_manager.manager"),
        ("from modules.password_manager import service_layer\n", "modules.password_manager"),
        (
            "from modules.password_manager.manager import get_password as gp\n",
            "modules.password_manager.manager",
        ),
        ("def execute(params):\n    import keyring\n    return {}\n", "keyring"),
        (
            "class P:\n    def execute(self, params):\n        def inner():\n"
            "            from keyring import get_password\n        return {}\n",
            "keyring",
        ),
        ("try:\n    import keyring\nexcept ImportError:\n    keyring = None\n", "keyring"),
        ("if False:\n    import modules.password_manager\n", "modules.password_manager"),
    ],
)
def test_static_forbidden_imports_are_detected(source: str, expected: str) -> None:
    assert find_forbidden_import(source) == expected


@pytest.mark.parametrize(
    "source",
    [
        "import os\nimport json\nfrom datetime import datetime\n",
        "import keyringlike\n",
        "import modules.password_manager_ui\n",
        "from modules.plugin_agent.plugin_interface import PluginBase\n",
        "from . import helpers\n",
        "text = 'import keyring'\n",
        "# import keyring\nx = 1\n",
        "",
    ],
)
def test_allowed_sources_pass(source: str) -> None:
    assert find_forbidden_import(source) is None


def test_unparseable_source_is_not_reported_as_forbidden() -> None:
    assert find_forbidden_import("def broken(:\n    import keyring\n") is None


@pytest.mark.xfail(
    reason=(
        "BUG: find_forbidden_import only inspects ast.Import/ast.ImportFrom.module; "
        "`from modules import password_manager` has module='modules' and passes"
    ),
    strict=True,
)
def test_from_parent_package_import_of_password_manager_is_detected() -> None:
    assert find_forbidden_import("from modules import password_manager\n") is not None


@pytest.mark.xfail(
    reason=(
        "BUG: core.secret_store (the store holding all API keys) and secretstorage are not "
        "in _FORBIDDEN_IMPORTS; a plugin can read every stored secret directly"
    ),
    strict=True,
)
@pytest.mark.parametrize(
    "source",
    [
        "from core.secret_store import get_secret\n",
        "import core.secret_store\n",
        "import secretstorage\n",
        "from modules.ai_bridge.providers.keys import read_key\n",
    ],
)
def test_other_secret_stores_are_forbidden(source: str) -> None:
    assert find_forbidden_import(source) is not None


@pytest.mark.xfail(
    reason="BUG: dynamic imports are invisible to the AST import scan; forbidden module loads anyway",
    strict=True,
)
@pytest.mark.parametrize(
    "source",
    [
        "kr = __import__('keyring')\n",
        "kr = __import__('key' + 'ring')\n",
        "import importlib\nkr = importlib.import_module('keyring')\n",
        "from importlib import import_module\npm = import_module('modules.password_manager')\n",
        "kr = getattr(__builtins__, '__import__')('keyring')\n",
        "import builtins\nkr = builtins.__import__('keyring')\n",
        "exec('import keyring')\n",
        "kr = eval(\"__import__('keyring')\")\n",
        "import sys\nkr = sys.modules.get('keyring')\n",
        "def execute(params):\n    def inner():\n        return __import__('keyring')\n    return {}\n",
    ],
)
def test_dynamic_imports_of_forbidden_modules_are_detected(source: str) -> None:
    assert find_forbidden_import(source) is not None
