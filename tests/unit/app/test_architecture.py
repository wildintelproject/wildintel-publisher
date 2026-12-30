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
import sys
from pathlib import Path

import pytest

PACKAGE = "wildintel_publisher"
SRC = Path(__file__).resolve().parents[3] / "src" / PACKAGE
FRAMEWORKS = ("boto3", "dishka", "dynaconf", "fastapi", "frictionless", "httpx", "huggingface_hub", "jinja2", "PIL", "pydantic",
              "rich", "starlette", "tenacity", "typer", "yaml")
PENDING: set[str] = set()
# Folders of modules/ that only group modules: each module inside is a module of its own, known by its own name.
GROUPS = {"repositories"}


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


def _glob(pattern: str) -> set[Path]:
    """The files that match, looking for a module in the groups too."""
    patterns = [pattern]
    if pattern.startswith("modules/*/"):
        patterns += [pattern.replace("modules/", f"modules/{group}/", 1) for group in GROUPS]
    return {p for each in patterns for p in SRC.glob(each)}


def _files(pattern: str) -> list[Path]:
    """The files that match, but for the infrastructure of the modules still pending."""
    return sorted(p for p in _glob(pattern) if not _is_pending(p))


def _modules() -> list[Path]:
    """The folder of each module."""
    top = [p for p in SRC.glob("modules/*") if p.is_dir() and p.name not in {"__pycache__", *GROUPS}]
    grouped = [p for group in GROUPS for p in SRC.glob(f"modules/{group}/*") if p.is_dir() and p.name != "__pycache__"]
    return sorted(top + grouped, key=lambda p: p.name)


def _in_modules(path: Path) -> tuple[str, ...]:
    """The parts of a file of modules/ from its module on."""
    parts = path.relative_to(SRC / "modules").parts
    return parts[1:] if parts[0] in GROUPS else parts


def _is_pending(path: Path) -> bool:
    if path.relative_to(SRC).parts[0] != "modules":
        return False
    parts = _in_modules(path)
    return len(parts) > 2 and parts[0] in PENDING and parts[1] == "infrastructure"


def _module_parts(name: str) -> list[str]:
    """The parts of an import of modules/ from its module on; none for anything else."""
    parts = name.split(".")
    if parts[:2] != [PACKAGE, "modules"]:
        return []
    return parts[3:] if parts[2:3] and parts[2] in GROUPS else parts[2:]


def _module_name(name: str) -> str | None:
    parts = _module_parts(name)
    return parts[0] if parts else None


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
                 r"|(?<![\w.])(?<!def )open\(|\bshutil\.|\bsubprocess\b|\bos\.(?!path\.sep)|\bjson\.(load|dump)\(|\b(requests|httpx|urllib(?!\.parse))\.")


@pytest.mark.parametrize("path", _files("modules/*/domain/**/*.py") + _files("modules/*/application/**/*.py"), ids=_name)
def test_the_domain_and_the_use_cases_touch_no_file_process_or_network(path: Path):
    found = [f"{n}: {line.strip()}" for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
             if _IO.search(line) and not line.lstrip().startswith(("#", '"""'))]
    assert not found, "\n".join(found)


@pytest.mark.parametrize("path", _files("modules/*/**/*.py"), ids=_name)
def test_a_module_uses_another_only_through_its_domain(path: Path):
    own = _in_modules(path)[0]
    wrong = {i for i in _imports(path) if _module_name(i) not in (None, own) and _module_parts(i)[1:2] != ["domain"]}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


@pytest.mark.parametrize("path", _files("modules/**/*.py"), ids=_name)
def test_a_module_needs_nothing_of_the_entry_points_nor_of_the_web_app(path: Path):
    outside = tuple(f"{PACKAGE}.{p}" for p in ("entrypoints", "web"))
    wrong = {i for i in _imports(path) if i.startswith(outside)}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


@pytest.mark.parametrize("path", [p for p in _files("entrypoints/**/*.py") if "wiring" not in p.parts and p != SRC / "entrypoints" / "config.py"], ids=_name)
def test_the_entry_points_take_of_a_module_its_contract_only(path: Path):
    # Its contract, and the models of its web API (infrastructure/api_schemas), as in the other apps.
    wrong = {i for i in _imports(path) if _module_name(i) not in {None, *PENDING} and ".infrastructure" in i
             and ".infrastructure.api_schemas" not in i}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


@pytest.mark.parametrize("module", [p for p in _modules() if p.name not in PENDING], ids=lambda p: p.name)
def test_each_module_says_in_its_readme_every_operation_of_its_contract(module: Path):
    readme = (module / "README.md").read_text(encoding="utf-8")
    ports = ast.parse((module / "domain" / "ports.py").read_text(encoding="utf-8"))
    operations = [f.name for c in ports.body if isinstance(c, ast.ClassDef) and c.name.endswith("Service")
                  for f in c.body if isinstance(f, ast.FunctionDef) and not f.name.startswith("_")]
    assert operations and not [o for o in operations if f"`{o}`" not in readme]


def test_the_package_has_the_folders_of_the_architecture_and_no_other():
    assert {p.name for p in SRC.iterdir() if p.is_dir() and p.name != "__pycache__"} == {"entrypoints", "modules", "shared", "web"}


def test_a_group_of_modules_holds_modules_only():
    """What a group had of its own would be of no module, and no rule between modules would hold it."""
    loose = [str(p.relative_to(SRC)) for group in GROUPS for p in SRC.glob(f"modules/{group}/*.py") if p.name != "__init__.py"]
    assert not loose, f"{loose} belong to no module"


def test_a_separated_module_has_its_three_layers():
    """A module leaves PENDING only with its domain, its use cases and its adapters."""
    modules = set(_modules())
    assert PENDING <= {p.name for p in modules}
    layers = ("domain", "application", "infrastructure")
    assert not [p.name for p in modules if p.name not in PENDING and not all((p / layer).is_dir() for layer in layers)]


@pytest.mark.parametrize("path", _files("shared/**/*.py"), ids=_name)
def test_the_shared_kernel_needs_no_module_and_no_entry_point(path: Path):
    wrong = {i for i in _imports(path) if i.startswith((f"{PACKAGE}.modules", f"{PACKAGE}.entrypoints", f"{PACKAGE}.web"))}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


# ── the rules of wildintel-uploader that were not checked here yet ──────────────────────────────────────────────────


def test_no_module_has_plugs():
    """No module's adapters are functions waiting to be given what they need: they are classes, given it when they are made."""
    assert not _glob("modules/*/infrastructure/plugs.py") and not (SRC / "shared" / "plugs.py").exists()


@pytest.mark.parametrize("path", sorted(SRC.rglob("*.py")), ids=lambda p: str(p.relative_to(SRC)))
def test_no_file_takes_a_private_name_of_another(path: Path):
    """What a file offers to the others is named so: a name with an underscore in front is its own, never imported from elsewhere."""
    taken = {f"{node.module}.{a.name}" for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
             if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("wildintel_publisher")
             for a in node.names if a.name.startswith("_") and not a.name.startswith("__")}
    assert not taken, f"{path.name} takes {sorted(taken)}"


@pytest.mark.parametrize("path", sorted(SRC.rglob("*.py")), ids=lambda p: str(p.relative_to(SRC)))
def test_no_file_reaches_for_a_private_name_of_another_module(path: Path):
    """What another module offers is named so: `rules._stamp` of a module imported from elsewhere is reaching into it, as `from rules import _stamp`
    would be."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: dict[str, str] = {}   # the names in this file that are modules of the app
    package = _module_of(path) if path.name == "__init__.py" else _module_of(path).rpartition(".")[0]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.startswith("wildintel_publisher") and a.asname:
                    modules[a.asname] = a.name
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                up = package.split(".")[: len(package.split(".")) - (node.level - 1)]
                base = ".".join([*up, *([base] if base else [])])
            for a in node.names:
                full = f"{base}.{a.name}"
                if full.startswith("wildintel_publisher") and ((SRC.parent / full.replace(".", "/")).with_suffix(".py").exists()
                                                             or (SRC.parent / full.replace(".", "/") / "__init__.py").exists()):
                    modules[a.asname or a.name] = full
    reached = {f"{modules[n.value.id]}.{n.attr}" for n in ast.walk(tree)
               if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in modules
               and n.attr.startswith("_") and not n.attr.startswith("__") and modules[n.value.id] != _module_of(path)}
    assert not reached, f"{path.name} reaches for {sorted(reached)}"


def test_a_port_a_class_of_the_app_implements_is_an_abc_and_a_protocol_is_only_a_narrow_view():
    """The ports a class of the app implements say so (ABC): it names the port, and a method it lacks fails when it is made, not when it is first
    used. A Protocol is for a narrow view of what was not written for that port — a module (StoredSettings: entrypoints.config), a Pydantic model
    (DeploymentRecord), a part of another contract (ImageDates, DeploymentSealer) —, met by its shape (#248)."""
    protocols = {}
    for path in [*_glob("modules/*/domain/**/*.py"), *SRC.glob("shared/*.py")]:
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.ClassDef) and any(ast.unparse(b) == "Protocol" for b in node.bases):
                protocols[node.name] = path
    implemented = sorted({f"{base} ({protocols[base].relative_to(SRC)}) by {node.name}"
                          for path in SRC.rglob("*.py") for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                          if isinstance(node, ast.ClassDef) and not any(ast.unparse(b) == "Protocol" for b in node.bases)
                          for base in (ast.unparse(b) for b in node.bases) if base in protocols})
    assert not implemented, f"Protocols a class implements by name — make them ABCs: {implemented}"


@pytest.mark.parametrize("path", _files("modules/**/*.py"), ids=_name)
def test_an_adapter_is_given_what_it_reads_of_the_settings_not_all_of_them(path: Path):
    """A module is given the section or the value of the settings it reads: it never loads the settings itself."""
    wrong = [n.lineno for n in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
             if (isinstance(n, ast.Name) and n.id == "load_settings") or (isinstance(n, ast.Attribute) and n.attr == "load_settings")
             or (isinstance(n, ast.alias) and n.name == "load_settings")]
    assert not wrong, f"{_name(path)} loads the settings at lines {wrong}"


# What of the shared kernel the domain and the use cases may lean on: plain Python, with no file, process or library.
SHARED_KERNEL = {f"{PACKAGE}.shared", f"{PACKAGE}.shared.errors", f"{PACKAGE}.shared.output_mode",
                 f"{PACKAGE}.shared.environment", f"{PACKAGE}.shared.background", f"{PACKAGE}.shared.documents",
                 f"{PACKAGE}.shared.urls"}


@pytest.mark.parametrize("path", _files("modules/*/domain/**/*.py") + _files("modules/*/application/**/*.py"), ids=_name)
def test_the_domain_and_the_use_cases_take_of_shared_only_its_plain_kernel(path: Path):
    shared = {n for n in _imports(path) if n == f"{PACKAGE}.shared" or n.startswith(f"{PACKAGE}.shared.")}
    assert shared <= SHARED_KERNEL, f"{_name(path)} takes {sorted(shared - SHARED_KERNEL)} of shared"


@pytest.mark.parametrize("name", sorted(SHARED_KERNEL - {f"{PACKAGE}.shared"}))
def test_the_plain_kernel_of_shared_imports_only_the_standard_library(name: str):
    path = SRC.parent / (name.replace(".", "/") + ".py")
    others = {n.split(".")[0] for n in _imports(path)} - {"__future__", PACKAGE}
    assert others <= set(sys.stdlib_module_names), f"{path.name} imports {sorted(others)}"


# What a module offers the others besides its contract (ports) — each said, with why: anything else of a module is its
# own, and may change without the others knowing.
PUBLISHED: dict[str, dict[str, str]] = {
    "products": {
        "envelope": "the types of product and the names of the files every one has",
        "citation": "how a dataset is cited, which every repository writes in its record",
        "limits": "how a size is checked against the limits of a record",
        "homepage": "which Hugging Face repository the homepage of a product points to",
        "hub": "whether a product is a dataset or a model on Hugging Face, and its address and licence there",
        "versions": "which version of a product is the highest",
    },
    "hfh": {"repository": "the rules of a Hugging Face dataset: its names and versions, which publishing needs"},
    "zenodo": {"deposit": "the rules of a deposition: its addresses, defaults and the name of its record"},
    "b2share": {"record": "the rules of a record: its addresses, defaults and the name of its file"},
    "gbif": {"registry": "the addresses and keys of GBIF's registry, to find a previous version"},
    "sessions": {"manifest": "how the secrets are left out of what a session keeps"},
}
CONTRACT = {"ports", "models", "errors", "settings"}


@pytest.mark.parametrize("path", _files("modules/*/**/*.py"), ids=_name)
def test_a_module_takes_of_another_only_what_that_one_offers(path: Path):
    own = _in_modules(path)[0]
    taken = [_module_parts(i) for i in _imports(path) if _module_name(i) not in (None, own)]
    wrong = sorted(".".join(p[:3]) for p in taken
                   if len(p) >= 3 and p[1] == "domain" and p[2] not in CONTRACT and p[2] not in PUBLISHED.get(p[0], {}))
    assert not wrong, f"{_name(path)} takes {wrong}: what a module has of its own is not offered"


def test_every_secret_of_the_settings_is_left_out_of_what_they_print():
    from wildintel_publisher.modules.settings.infrastructure import schema

    printed = [
        f"{section}.{name}" for section, info in schema.Settings.model_fields.items()
        for name, field in info.annotation.model_fields.items()
        if isinstance(field.json_schema_extra, dict) and field.json_schema_extra.get("secret") and field.repr
    ]
    assert not printed, f"Secrets that a log of the settings would show: {printed}"


_FILESYSTEM = {"exists", "is_file", "is_dir", "stat", "resolve", "open", "read_text", "write_text", "read_bytes",
               "write_bytes", "iterdir", "glob", "rglob", "mkdir", "unlink", "rmdir", "touch"}


@pytest.mark.parametrize("path", _files("modules/*/domain/**/*.py") + _files("modules/*/application/**/*.py"), ids=_name)
def test_the_filesystem_is_reached_through_a_port_and_no_other_way(path: Path):
    """A port is `self._something.is_file(path)`. A call on a path made on the spot, on `self`, `Path`, `os`, `shutil` or
    `json` is the layer serving itself."""
    wrong = [f"{n.lineno}: {ast.unparse(n)}" for n in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _FILESYSTEM
             and (isinstance(n.func.value, ast.Call)
                  or (isinstance(n.func.value, ast.Name) and n.func.value.id in {"self", "Path", "os", "shutil", "json"}))]
    assert not wrong, f"{_name(path)} reaches the filesystem on its own: {wrong}"


def test_the_modules_do_not_reach_each_other_in_a_ring():
    """A module may use another, but the way must not come back: if it does, they are one module badly split."""
    graph: dict[str, set[str]] = {}
    for path in _files("modules/*/**/*.py"):
        own = _in_modules(path)[0]
        graph.setdefault(own, set()).update(m for m in map(_module_name, _imports(path)) if m and m != own)

    def reaches(start: str) -> set[str]:
        seen, stack = set(), list(graph.get(start, ()))
        while stack:
            module = stack.pop()
            if module not in seen:
                seen.add(module)
                stack += list(graph.get(module, ()))
        return seen

    rings = sorted({tuple(sorted((a, b))) for a, to in graph.items() for b in to if a in reaches(b)})
    assert not rings, f"modules that reach each other: {rings}"


@pytest.mark.parametrize("path", _files("entrypoints/api/*.py"), ids=_name)
def test_a_route_is_given_what_it_uses_and_builds_nothing(path: Path):
    """A router asks for a contract as FromDishka[...]; only the container (entrypoints/wiring) puts one together."""
    wrong = {i for i in _imports(path) if i.startswith(f"{PACKAGE}.entrypoints.wiring")}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


@pytest.mark.parametrize("path", [p for p in _files("entrypoints/api/*.py") if p.name != "api_schemas.py"], ids=_name)
def test_a_router_declares_no_schema_of_its_own(path: Path):
    """What the API takes and answers is declared in the api_schemas of its module (modules/<m>/infrastructure), and what is of
    no module in entrypoints/api/api_schemas.py."""
    wrong = [n.name for n in ast.parse(path.read_text(encoding="utf-8")).body
             if isinstance(n, ast.ClassDef) and {"BaseModel", "Answer", "ExactAnswer"} & set(map(ast.unparse, n.bases))]
    assert not wrong, f"{_name(path)} declares {wrong}"


@pytest.mark.parametrize("path", _files("entrypoints/api/*.py"), ids=_name)
def test_a_router_touches_no_disk_or_network_and_reads_no_setting(path: Path):
    """A router translates a request: what looks at a file, calls out or chooses a folder is behind a service."""
    wrong = []
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)):
            continue
        owner, called = ast.unparse(n.func.value), n.func.attr
        if (called in _FILESYSTEM - {"open"} or (owner == "httpx" and called[0].isupper())
                or (owner == "config" and called.startswith("get_"))):
            wrong.append(f"{n.lineno}: {ast.unparse(n)}")
    assert not wrong, f"{_name(path)} does it itself: {wrong}"


@pytest.mark.parametrize("path", _files("entrypoints/cli/*.py"), ids=_name)
def test_a_command_is_given_what_it_uses_and_builds_nothing(path: Path):
    """As a router does: from the container, not from the functions that put a service together."""
    wrong = {i for i in _imports(path) if i.startswith(f"{PACKAGE}.entrypoints.wiring") and ".wiring.container" not in i}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


@pytest.mark.parametrize("path", _files("entrypoints/api/*.py"), ids=_name)
def test_a_router_takes_of_shared_only_its_plain_kernel(path: Path):
    """A helper of shared that reads a disk or calls out is used by an adapter, behind a service a router is given."""
    shared = {n for n in _imports(path) if n == f"{PACKAGE}.shared" or n.startswith(f"{PACKAGE}.shared.")}
    extra = shared - SHARED_KERNEL - {f"{PACKAGE}.shared.answers"}
    assert not extra, f"{_name(path)} takes {sorted(extra)}"

_ROUTERS = {p.stem for p in _files("entrypoints/api/*.py")} - {"__init__", "api_schemas", "problems"}
_CORE = _files("modules/*/domain/**/*.py") + _files("modules/*/application/**/*.py")


@pytest.mark.parametrize("path", _files("entrypoints/api/*.py"), ids=_name)
def test_a_router_does_not_import_another(path: Path):
    others = {f"{PACKAGE}.entrypoints.api.{name}" for name in _ROUTERS - {path.stem}}
    assert not _imports(path) & others, f"{_name(path)} imports {sorted(_imports(path) & others)}"


@pytest.mark.parametrize("path", _files("entrypoints/cli/*.py"), ids=_name)
def test_the_command_line_does_not_lean_on_the_api(path: Path):
    wrong = {i for i in _imports(path) if i.startswith(f"{PACKAGE}.entrypoints.api")}
    assert not wrong, f"{_name(path)} imports {sorted(wrong)}"


@pytest.mark.parametrize("path", _files("entrypoints/**/*.py"), ids=_name)
def test_the_entry_points_know_no_service_library(path: Path):
    libraries = {i.split(".")[0] for i in _imports(path)} & {"boto3", "httpx", "huggingface_hub", "requests"}
    assert not libraries, f"{_name(path)} imports {sorted(libraries)}"


@pytest.mark.parametrize("path", _CORE, ids=_name)
def test_public_functions_are_annotated(path: Path):
    body = ast.parse(path.read_text(encoding="utf-8")).body  # not the helpers inside a function
    methods = [m for c in body if isinstance(c, ast.ClassDef) for m in c.body]
    missing = []
    for node in body + methods:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            args = node.args.posonlyargs + node.args.args + node.args.kwonlyargs
            if node.returns is None or any(a.annotation is None and a.arg not in ("self", "cls") for a in args):
                missing.append(f"{node.lineno}: {node.name}")
    assert not missing, f"{_name(path)} leaves types out at {missing}"


@pytest.mark.parametrize("path", _files("entrypoints/api/*.py"), ids=_name)
def test_no_route_is_a_coroutine(path: Path):
    """A route runs in the pool of threads, where blocking does not stop the app; what goes on afterwards has its own."""
    wrong = [n.name for n in ast.parse(path.read_text(encoding="utf-8")).body
             if isinstance(n, ast.AsyncFunctionDef) and any("router" in ast.unparse(d) for d in n.decorator_list)]
    assert not wrong, f"{_name(path)} has coroutine routes: {wrong}"


@pytest.mark.parametrize("path", _files("modules/*/domain/ports.py"), ids=_name)
def test_the_ports_name_their_shapes(path: Path):
    """A bare ``dict``, ``list``, ``set`` or ``tuple`` says nothing of what is passed."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    annotations = [n.annotation for n in ast.walk(tree) if isinstance(n, (ast.arg, ast.AnnAssign)) and n.annotation]
    annotations += [n.returns for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.returns]
    keyed = {id(n.value) for a in annotations for n in ast.walk(a) if isinstance(n, ast.Subscript)}
    bare = [n.lineno for a in annotations for n in ast.walk(a)
            if isinstance(n, ast.Name) and n.id in {"dict", "list", "set", "tuple"} and id(n) not in keyed]
    assert not bare, f"{_name(path)} has a bare container at lines {bare}"
