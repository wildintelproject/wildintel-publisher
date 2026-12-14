"""What the code that prepares a product tells the person while it works: on the terminal, or in the log.

The adapters of the products are registered once for the whole process and their functions are called from many places,
so where they say it is chosen by the entry point, once: the command line says it on the terminal (the default), the web
app in the log (``use_log``, when it starts).
"""
from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator
from typing import Protocol, TypeVar

from rich.console import Console
from rich.markup import render
from rich.progress import track as rich_track

T = TypeVar("T")

_logger = logging.getLogger("wildintel_publisher.progress")


class Output(Protocol):
    """Where the progress goes."""
    def say(self, message: str) -> None:
        """Says something.

        Args:
            message: What is said; it may carry rich markup.
        """

    def track(self, items: Iterable[T], *, description: str, total: int | None = None) -> Iterator[T]:
        """The items of a loop that takes a while.

        Args:
            items: What is gone through.
            description: What is being done.
            total: How many there are, if the items do not say.

        Returns:
            The same items, one by one.
        """


class TerminalOutput:
    """The terminal, with rich: markup, and a progress bar for the loops."""
    def __init__(self) -> None:
        """Opens the console."""
        self._console = Console()

    def say(self, message: str) -> None:
        """See ``Output.say``."""
        self._console.print(message)

    def track(self, items: Iterable[T], *, description: str, total: int | None = None) -> Iterator[T]:
        """See ``Output.track``."""
        return iter(rich_track(items, description=description, total=total, console=self._console))


class LogOutput:
    """The log: plain text, with no markup and no progress bar."""
    def say(self, message: str) -> None:
        """See ``Output.say``."""
        _logger.info(render(message).plain)

    def track(self, items: Iterable[T], *, description: str, total: int | None = None) -> Iterator[T]:
        """See ``Output.track``."""
        _logger.info("%s ...", description)
        return iter(items)


# The two there are: the services that are given where to say it take their ``say``.
TERMINAL = TerminalOutput()
LOG = LogOutput()

_current: Output = TERMINAL


def use_log() -> None:
    """From now on, everything is said in the log: what the web app does."""
    global _current
    _current = LOG


def use_terminal() -> None:
    """From now on, everything is said on the terminal: the default."""
    global _current
    _current = TERMINAL


def say(message: str) -> None:
    """Says something where the entry point chose.

    Args:
        message: What is said; it may carry rich markup.
    """
    _current.say(message)


def track(items: Iterable[T], *, description: str, total: int | None = None) -> Iterator[T]:
    """The items of a loop that takes a while, with a progress bar on the terminal.

    Args:
        items: What is gone through.
        description: What is being done.
        total: How many there are, if the items do not say.

    Returns:
        The same items, one by one.
    """
    return _current.track(items, description=description, total=total)
