"""Each module says what it does, its contract and how it is used in a README.md beside it — the docstring of its package
points there —, and the developer guide links it. An operation that is not named in its README is a README out of date."""
import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
MODULES = ROOT / "src" / "wildintel_publisher" / "modules"
GUIDE = ROOT / "docs" / "developer-guide.md"
# By their path under modules/: those of repositories/ are modules of their own.
NAMES = sorted(p.parent.parent.relative_to(MODULES).as_posix() for p in MODULES.rglob("domain/ports.py"))


def _contract(module: str) -> set[str]:
    """The contract of a module: its …Service classes and their operations."""
    tree = ast.parse((MODULES / module / "domain" / "ports.py").read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name.endswith("Service"):
            found.add(node.name)
            found |= {
                item.name for item in node.body
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and not item.name.startswith("_")
            }
    return found


def test_the_modules_are_found():
    assert "reports" in NAMES and "repositories/zenodo" in NAMES


@pytest.mark.parametrize("module", NAMES)
def test_each_module_has_a_readme_that_names_its_contract(module: str):
    readme = MODULES / module / "README.md"
    assert readme.is_file(), f"{module} has no README.md"
    text = readme.read_text(encoding="utf-8")
    missing = sorted(part for part in _contract(module) if f"`{part}`" not in text)
    assert _contract(module) and not missing, f"{module}/README.md does not name {missing}"


@pytest.mark.parametrize("module", NAMES)
def test_the_package_of_each_module_points_to_its_readme(module: str):
    doc = ast.get_docstring(ast.parse((MODULES / module / "__init__.py").read_text(encoding="utf-8"))) or ""
    assert "README.md" in doc


@pytest.mark.parametrize("module", NAMES)
def test_the_developer_guide_links_the_readme_of_each_module(module: str):
    """By an address of the repository: it works in the guide published and read on GitHub alike."""
    assert f"/blob/development/src/wildintel_publisher/modules/{module}/README.md)" in GUIDE.read_text(encoding="utf-8")
