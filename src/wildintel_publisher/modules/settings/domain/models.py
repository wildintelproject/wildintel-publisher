"""The records of the settings."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ConfigInfo:
    """One settings file the user can switch to."""
    id: str
    name: str
    path: str
    active: bool
