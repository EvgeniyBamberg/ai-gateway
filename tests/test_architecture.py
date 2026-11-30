"""Architecture rules as tests. Agents break these quietly, so the build breaks loudly instead."""

import ast
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).parent.parent / "src" / "ai_gateway"
DOMAIN = SRC / "domain"
MAX_MODULE_LINES = 250


def imported_roots(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module)
    return names


@pytest.mark.parametrize("module", sorted(DOMAIN.rglob("*.py")), ids=lambda p: p.name)
def test_domain_depends_only_on_stdlib_and_itself(module: Path) -> None:
    forbidden = {
        name
        for name in imported_roots(module)
        if not name.startswith("ai_gateway.domain")
        and name.split(".")[0] not in sys.stdlib_module_names
        and name != "__future__"
    }
    assert not forbidden, f"{module.name} imports outside the domain: {forbidden}"


@pytest.mark.parametrize(
    "module", sorted((SRC / "application").rglob("*.py")), ids=lambda p: p.name
)
def test_application_does_not_know_infrastructure_or_api(module: Path) -> None:
    leaked = {
        name
        for name in imported_roots(module)
        if name.startswith(("ai_gateway.infrastructure", "ai_gateway.api"))
    }
    assert not leaked, f"{module.name} must use ports, not adapters: {leaked}"


@pytest.mark.parametrize("module", sorted(SRC.rglob("*.py")), ids=lambda p: p.name)
def test_modules_stay_small(module: Path) -> None:
    lines = len(module.read_text(encoding="utf-8").splitlines())
    assert lines <= MAX_MODULE_LINES, f"{module.name}: {lines} lines, split it by responsibility"
