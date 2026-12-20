"""Work that goes on after whoever asked for it has been answered: each on a thread of its own, so that no route has to be
on an event loop to start it."""
from __future__ import annotations

import asyncio
import contextvars
import threading
from collections.abc import Coroutine
from typing import Any


def start(coroutine: Coroutine[Any, Any, Any], running: set[threading.Thread], name: str | None = None) -> None:
    """Runs a coroutine to its end on a new thread, with the context of the caller.

    Args:
        coroutine: The work.
        running: Holds the thread while it goes.
        name: What the work is known by, for ``going``.

    Raises:
        RuntimeError: no thread can be started; the coroutine has not run.
    """
    context = contextvars.copy_context()

    def work() -> None:
        """Runs it, then lets go of the thread."""
        try:
            context.run(asyncio.run, coroutine)
        finally:
            running.discard(thread)

    thread = threading.Thread(target=work, daemon=True, name=name)
    running.add(thread)
    try:
        thread.start()
    except BaseException:
        running.discard(thread)
        raise


def wait(running: set[threading.Thread]) -> None:
    """Waits for the work that is going.

    Args:
        running: Its threads.
    """
    for thread in list(running):
        thread.join()


def going(running: set[threading.Thread], name: str) -> bool:
    """Whether the work of a name has not ended yet, what it does after saying how it went included.

    Args:
        running: The threads that are going.
        name: The work.

    Returns:
        True while its thread is there.
    """
    return any(thread.name == name for thread in list(running))
