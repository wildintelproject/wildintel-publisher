"""The keywords of a product."""
from __future__ import annotations

from typing import Any


def normalize_keywords(value: Any) -> list[str]:
    """Keywords as they are kept: trimmed, none empty, none twice (capitals do not tell them apart).

    Args:
        value: A list, or words separated by commas; anything else gives none.

    Returns:
        The keywords, in the order they were written.

    Examples:
        >>> normalize_keywords("camera-trap, wildlife , Camera-Trap,, yolo")
        ['camera-trap', 'wildlife', 'yolo']
        >>> normalize_keywords(["deer", " ", 3, "deer"])
        ['deer', '3']
        >>> normalize_keywords(None)
        []
    """
    if isinstance(value, str):
        value = value.split(",")
    if not isinstance(value, (list, tuple)):
        return []
    seen: set[str] = set()
    keywords = []
    for item in value:
        if isinstance(item, (dict, list, tuple, set)) or item is None:
            continue
        word = str(item).strip()
        if word and word.lower() not in seen:
            seen.add(word.lower())
            keywords.append(word)
    return keywords
