"""What the routes ask Dishka for, the container of the app gives."""
import ast
import importlib
from pathlib import Path

import pytest

API = Path(__file__).resolve().parents[3] / "src" / "wildintel_publisher" / "entrypoints" / "api"


def _asked() -> list[tuple[str, str]]:
    """(router, contract) of every FromDishka[...] of the routers."""
    return sorted({
        (path.stem, node.slice.id)
        for path in API.glob("*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id == "FromDishka"
    })


@pytest.mark.parametrize("router, contract", _asked())
def test_the_container_gives_what_a_route_asks_for(router, contract):
    """A contract with no provider only fails when its route is called."""
    from wildintel_publisher.entrypoints.wiring import make_app_container

    asked = getattr(importlib.import_module(f"wildintel_publisher.entrypoints.api.{router}"), contract)

    assert isinstance(make_app_container().get(asked), asked)
