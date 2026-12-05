"""Which of the versions of a product is the highest."""
from __future__ import annotations

import re
from typing import Optional, Sequence


def _version_key(version: str) -> tuple:
    """What a version is compared by.

    Args:
        version: The version.

    Returns:
        Its parts, numbers as numbers.

    Examples:
        >>> _version_key("v1.10")
        (1, 10)
    """
    return tuple(int(part) if part.isdigit() else part for part in re.split(r"[.\-]", version.lstrip("vV")))


def highest_version(versions: Sequence[Optional[str]]) -> Optional[str]:
    """The highest of the versions that say something, comparing their numbers as numbers.

    Args:
        versions: The versions, some may be None.

    Returns:
        The highest, or None if none says.

    Examples:
        >>> highest_version(["1.9", None, "1.10"])
        '1.10'
    """
    known = [v for v in versions if v]
    if not known:
        return None
    try:
        return max(known, key=_version_key)
    except TypeError:  # mixed numeric/text parts — can't order them
        return known[0]
