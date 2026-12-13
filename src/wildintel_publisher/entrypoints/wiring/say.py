"""What the services say as they work, for the entry point that runs them."""
from __future__ import annotations

import logging
from collections.abc import Callable

from rich.console import Console

Say = Callable[[str], None]

_progress = logging.getLogger("wildintel_publisher.progress")

# What the command line says: the terminal, the same one for every service.
terminal_say: Say = Console().print


def log_say(message: str) -> None:
    """Says it in the log: what the web app does, which has no terminal to print to.

    Args:
        message: What is said.
    """
    _progress.info(message)
