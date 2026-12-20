"""What the commands use, from the same providers as the web app."""
from __future__ import annotations

from collections.abc import Callable
from functools import cache
from typing import TypeVar

from dishka import Container

from wildintel_publisher.entrypoints.wiring.container import make_cli_container

_Contract = TypeVar("_Contract")


@cache
def _container() -> Container:
    """The container, made when a command first needs it.

    Returns:
        It.
    """
    return make_cli_container()


def service(contract: Callable[..., _Contract]) -> _Contract:
    """What a contract of a module is given by.

    Args:
        contract: The contract.

    Returns:
        The service.
    """
    # Typed as a callable: mypy refuses an abstract class where a type[...] is asked for, and every contract is one.
    return _container().get(contract)
