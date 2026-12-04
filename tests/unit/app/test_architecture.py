"""The layers of the modules keep to themselves — checked on the imports of their files.

- The domain of a module is plain Python: no framework, nothing of an infrastructure.
- Its application (the use cases) uses its domain only.
- A module uses another only through its domain, and never imports the entry points.
- No module asks for the entry points or the web app: what it needs comes in.

The modules of PENDING are not wholly separated yet: their infrastructure still holds code of every kind, so the rules do
not hold it. What they already have of domain and application is held like any other. The list only shrinks.
"""
import ast
import re
from pathlib import Path

import pytest

PACKAGE = "wildintel_publisher"
SRC = Path(__file__).resolve().parents[3] / "src" / PACKAGE
FRAMEWORKS = ("boto3", "dishka", "dynaconf", "fastapi", "frictionless", "httpx", "huggingface_hub", "jinja2", "PIL", "pydantic",
              "rich", "starlette", "tenacity", "typer", "yaml")
PENDING = {"b2share", "gbif", "hfh", "products", "publishing", "s3", "sources", "zenodo"}


def _module_of(path: Path) -> str:
    parts = path.relative_to(SRC.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _imports(path: Path) -> set[str]:
    """What a file imports, by the absolute name — relative imports resolved where the file is."""
    names: set[str] = set()
    package = _module_of(path) if path.name == "__init__.py" else _module_of(path).rpartition(".")[0]
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                up = package.split(".")[: len(package.split(".")) - (node.level - 1)]
                base = ".".join([*up, *([base] if base else [])])
            names.add(base)
            # `from package import module` imports that module too
            for a in node.names:
                target = SRC.parent / f"{base}.{a.name}".replace(".", "/")
                if target.with_suffix(".py").exists() or (target / "__init__.py").exists():
                    names.add(f"{base}.{a.name}")
    return names


def _files(pattern: str) -> list[Path]:
    """The files that match, but for the infrastructure of the modules still pending."""
    return sorted(p for p in SRC.glob(pattern) if not _is_pending(p))


def _is_pending(path: Path) -> bool:
    parts = path.relative_to(SRC).parts
    return parts[0] == "modules" and len(parts) > 3 and parts[1] in PENDING and parts[2] == "infrastructure"


def _module_name(name: str) -> str | None:
    parts = name.split(".")
    return parts[2] if len(parts) > 2 and parts[:2] == [PACKAGE, "modules"] else None


def _name(path: Path) -> str:
    return str(path.relative_to(SRC))


@pytest.mark.parametrize("path", _files("modules/*/domain/**/*.py"), ids=_name)
def test_the_domain_is_plain_python(path: Path):
    wrong = {i for i in _imports(path) if i.split(".")[0] in FRAMEWORKS or ".infrastructure" in i or ".application" in i}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


@pytest.mark.parametrize("path", _files("modules/*/application/**/*.py"), ids=_name)
def test_the_use_cases_use_their_domain_only(path: Path):
    wrong = {i for i in _imports(path) if i.split(".")[0] in FRAMEWORKS or ".infrastructure" in i}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


@pytest.mark.parametrize("path", _files("modules/*/infrastructure/**/*.py"), ids=_name)
def test_an_adapter_asks_the_ports_not_the_use_cases(path: Path):
    wrong = {i for i in _imports(path) if ".application" in i}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


_IO = re.compile(r"\.(read_text|write_text|read_bytes|write_bytes|rglob|glob|iterdir|mkdir|unlink|rmdir|touch)\(|\.(is_file|is_dir|exists|stat|resolve)\(\)"
                 r"|(?<![\w.])(?<!def )open\(|\bshutil\.|\bsubprocess\b|\bos\.(?!path\.sep)|\bjson\.(load|dump)\(|\b(requests|httpx|urllib)\.")


@pytest.mark.parametrize("path", _files("modules/*/domain/**/*.py") + _files("modules/*/application/**/*.py"), ids=_name)
def test_the_domain_and_the_use_cases_touch_no_file_process_or_network(path: Path):
    found = [f"{n}: {line.strip()}" for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
             if _IO.search(line) and not line.lstrip().startswith(("#", '"""'))]
    assert not found, "\n".join(found)


@pytest.mark.parametrize("path", _files("modules/*/**/*.py"), ids=_name)
def test_a_module_uses_another_only_through_its_domain(path: Path):
    own = path.relative_to(SRC / "modules").parts[0]
    wrong = {i for i in _imports(path) if i.startswith(f"{PACKAGE}.modules.") and i.split(".")[2] != own
             and (len(i.split(".")) < 4 or i.split(".")[3] != "domain")}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


@pytest.mark.parametrize("path", _files("modules/**/*.py"), ids=_name)
def test_a_module_needs_nothing_of_the_entry_points_nor_of_the_web_app(path: Path):
    outside = tuple(f"{PACKAGE}.{p}" for p in ("entrypoints", "web"))
    wrong = {i for i in _imports(path) if i.startswith(outside)}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


@pytest.mark.parametrize("path", [p for p in _files("entrypoints/**/*.py") if "wiring" not in p.parts and p != SRC / "entrypoints" / "config.py"], ids=_name)
def test_the_entry_points_take_of_a_module_its_contract_and_its_api_schemas_only(path: Path):
    wrong = {i for i in _imports(path) if _module_name(i) not in {None, *PENDING} and ".infrastructure" in i
             and not i.endswith(".infrastructure.api_schemas")}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


@pytest.mark.parametrize("module", sorted(p for p in SRC.glob("modules/*") if p.is_dir() and p.name not in {"__pycache__", *PENDING}), ids=lambda p: p.name)
def test_each_module_says_in_its_readme_every_operation_of_its_contract(module: Path):
    readme = (module / "README.md").read_text(encoding="utf-8")
    ports = ast.parse((module / "domain" / "ports.py").read_text(encoding="utf-8"))
    operations = [f.name for c in ports.body if isinstance(c, ast.ClassDef) and c.name.endswith("Service")
                  for f in c.body if isinstance(f, ast.FunctionDef) and not f.name.startswith("_")]
    assert operations and not [o for o in operations if f"`{o}`" not in readme]


def test_the_package_has_the_folders_of_the_architecture_and_no_other():
    assert {p.name for p in SRC.iterdir() if p.is_dir() and p.name != "__pycache__"} == {"entrypoints", "modules", "shared", "web"}


def test_a_separated_module_has_its_three_layers():
    """A module leaves PENDING only with its domain, its use cases and its adapters."""
    modules = {p for p in SRC.glob("modules/*") if p.is_dir() and p.name != "__pycache__"}
    assert PENDING <= {p.name for p in modules}
    layers = ("domain", "application", "infrastructure")
    assert not [p.name for p in modules if p.name not in PENDING and not all((p / layer).is_dir() for layer in layers)]


@pytest.mark.parametrize("path", _files("shared/**/*.py"), ids=_name)
def test_the_shared_kernel_needs_no_module_and_no_entry_point(path: Path):
    wrong = {i for i in _imports(path) if i.startswith((f"{PACKAGE}.modules", f"{PACKAGE}.entrypoints", f"{PACKAGE}.web"))}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"
