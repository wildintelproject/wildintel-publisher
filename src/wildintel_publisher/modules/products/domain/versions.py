"""Which of the versions of a product is the highest."""
from __future__ import annotations

import re
from typing import Optional, Sequence

# Numbers separated by dots, as in semantic versioning: an optional "v", a pre-release after "-" and a build after "+".
_VERSION = re.compile(r"[vV]?(\d+(?:\.\d+)*)(?:-([0-9A-Za-z.\-]+))?(?:\+[0-9A-Za-z.\-]+)?")


def _version_key(version: str) -> tuple:
    """What a version is compared by; any two keys can be compared.

    A pre-release goes before its release, and what is not a version (a tag such as ``latest``) before every version.

    Args:
        version: The version.

    Returns:
        The key.

    Examples:
        >>> _version_key("1.9") < _version_key("v1.10")
        True
        >>> _version_key("1.0-beta") < _version_key("1.0")
        True
        >>> _version_key("latest") < _version_key("0.1")
        True
    """
    match = _VERSION.fullmatch(version.strip())
    if match is None:
        return (0, version)
    numbers, pre_release = match.groups()
    if pre_release is None:
        rank: tuple = (1,)
    else:
        # Numbers as numbers, and before words.
        rank = (0, tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"[.\-]", pre_release)))
    return (1, tuple(int(part) for part in numbers.split(".")), rank)


def highest_version(versions: Sequence[Optional[str]]) -> Optional[str]:
    """The highest of the versions that say something, comparing their numbers as numbers.

    Args:
        versions: The versions, some may be None.

    Returns:
        The highest, or None if none says.

    Examples:
        >>> highest_version(["1.9", None, "1.10"])
        '1.10'
        >>> highest_version(["1.0", "1.0-beta", "latest"])
        '1.0'
    """
    return max((v for v in versions if v), key=_version_key, default=None)
