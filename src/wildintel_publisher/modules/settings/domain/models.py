"""The records of the settings."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ConfigInfo:
    """One settings file the user can switch to.

    Attributes:
        id: Its id.
        name: What it is called.
        path: Its file, written or not.
        active: Whether it is the one in use.
    """
    id: str
    name: str
    path: str
    active: bool
