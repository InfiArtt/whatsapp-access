"""NVDA carries only the parts of Python's standard library it uses itself, and NVDA 2025 carries fewer than
NVDA 2026: "import secrets" stopped the whole add-on from loading in NVDA 2025.3."""

import ast

import pytest
from conftest import PACKAGE_DIR

MODULES = sorted(PACKAGE_DIR.glob("*.py"))
# Seen missing in NVDA 2025.3's log; os.urandom stands in for secrets.
MISSING_IN_NVDA_2025 = {"optparse", "secrets"}


@pytest.mark.parametrize("path", MODULES, ids=lambda path: path.name)
def test_no_module_missing_in_nvda_2025_is_imported(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imported.add(node.module.split(".")[0])
    assert imported & MISSING_IN_NVDA_2025 == set()
