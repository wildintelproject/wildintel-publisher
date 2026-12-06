"""The ports and who implements them — checked on the classes themselves.

- Every port has a class of the app that implements it.
- No class that implements a port is left abstract.
- Each one takes what its port says it takes, so that whoever calls the port can call it.
"""
import importlib
import inspect
import pkgutil

import pytest

import wildintel_publisher

for _info in pkgutil.walk_packages(wildintel_publisher.__path__, "wildintel_publisher."):
    if _info.name.startswith(("wildintel_publisher.modules.", "wildintel_publisher.entrypoints.wiring")):
        importlib.import_module(_info.name)


def _subclasses(of: type) -> set[type]:
    """Those of the app, however far down."""
    found = set()
    for each in of.__subclasses__():
        found |= _subclasses(each)
        if each.__module__.startswith("wildintel_publisher."):
            found.add(each)
    return found


def _classes_of(package: str):
    for info in pkgutil.walk_packages(wildintel_publisher.__path__, "wildintel_publisher."):
        if info.name.startswith("wildintel_publisher.modules.") and f".{package}." in info.name:
            module = importlib.import_module(info.name)
            yield from (c for _, c in inspect.getmembers(module, inspect.isclass) if c.__module__ == info.name)


PORTS = sorted((c for c in _classes_of("domain") if getattr(c, "__abstractmethods__", None)), key=lambda c: c.__qualname__)
IMPLEMENTATIONS = sorted(
    {(port, each) for port in PORTS for each in _subclasses(port) if ".domain." not in each.__module__},
    key=lambda pair: (pair[0].__qualname__, pair[1].__module__, pair[1].__qualname__),
)


def _name(value: type) -> str:
    return value.__qualname__


def test_there_are_ports_to_check():
    assert PORTS and IMPLEMENTATIONS


@pytest.mark.parametrize("port", PORTS, ids=_name)
def test_a_port_is_implemented(port: type):
    assert [c for c in _subclasses(port) if not inspect.isabstract(c)], f"nothing implements {port.__qualname__}"


@pytest.mark.parametrize("port, implementation", IMPLEMENTATIONS, ids=_name)
def test_an_implementation_is_not_left_abstract(port: type, implementation: type):
    # A base of other adapters may leave what is theirs to them.
    if not _subclasses(implementation):
        missing = sorted(getattr(implementation, "__abstractmethods__", ()))
        assert not missing, f"{implementation.__qualname__} lacks {missing}"


def _differences(expected: inspect.Signature, found: inspect.Signature) -> list[str]:
    """Why a call that the port accepts might not be accepted by the implementation."""
    wrong = []
    kinds = {p.kind for p in found.parameters.values()}
    positional = (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    in_order = [n for n, p in expected.parameters.items() if p.kind in positional]
    if [n for n, p in found.parameters.items() if p.kind in positional][: len(in_order)] != in_order \
            and inspect.Parameter.VAR_POSITIONAL not in kinds:
        wrong.append(f"positional parameters are not {in_order}")
    for name, parameter in expected.parameters.items():
        other = found.parameters.get(name)
        if other is None:
            catch_all = inspect.Parameter.VAR_KEYWORD if parameter.kind is not inspect.Parameter.VAR_POSITIONAL \
                else inspect.Parameter.VAR_POSITIONAL
            if catch_all not in kinds:
                wrong.append(f"{name!r} is not taken")
            continue
        if parameter.default is not inspect.Parameter.empty and other.default is inspect.Parameter.empty:
            wrong.append(f"{name!r} lost its default")
        if parameter.kind is inspect.Parameter.KEYWORD_ONLY and other.kind is inspect.Parameter.POSITIONAL_ONLY:
            wrong.append(f"{name!r} cannot be given by name")
    optional = (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
    wrong += [f"{n!r} is required and the port has no such parameter" for n, p in found.parameters.items()
              if n not in expected.parameters and p.default is inspect.Parameter.empty and p.kind not in optional]
    return wrong


@pytest.mark.parametrize("port, implementation", IMPLEMENTATIONS, ids=_name)
def test_an_implementation_takes_what_its_port_says(port: type, implementation: type):
    wrong = []
    for name in sorted(port.__abstractmethods__):
        expected, found = inspect.getattr_static(port, name), inspect.getattr_static(implementation, name)
        if type(expected) is not type(found):
            wrong.append(f"{name}: a {type(found).__name__}, the port has a {type(expected).__name__}")
            continue
        if not inspect.isfunction(expected) or getattr(found, "__isabstractmethod__", False):
            continue
        if inspect.iscoroutinefunction(expected) != inspect.iscoroutinefunction(found):
            wrong.append(f"{name}: only one of the two is async")
        wrong += [f"{name}: {why}" for why in _differences(inspect.signature(expected), inspect.signature(found))]
    assert not wrong, f"{implementation.__qualname__} differs from {port.__qualname__}: {wrong}"
