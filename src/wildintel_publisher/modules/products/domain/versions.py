"""Which of the versions of a product is the highest."""
from __future__ import annotations

import re
from typing import Optional, Sequence


def _version_key(version: str) -> tuple:
    return tuple(int(part) if part.isdigit() else part for part in re.split(r"[.\-]", version.lstrip("vV")))


def highest_version(versions: Sequence[Optional[str]]) -> Optional[str]:
    """The highest of the versions that say something, comparing their numbers as numbers; None if none does."""
    known = [v for v in versions if v]
    if not known:
        return None
    try:
        return max(known, key=_version_key)
    except TypeError:  # mixed numeric/text parts — can't order them
        return known[0]
