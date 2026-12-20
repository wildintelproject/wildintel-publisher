"""ORCID iDs of the authors."""
from __future__ import annotations

import re

_ORCID = re.compile(r"^(\d{4})-?(\d{4})-?(\d{4})-?(\d{3}[\dX])$")
_PREFIXES = ("https://orcid.org/", "http://orcid.org/", "https://www.orcid.org/", "http://www.orcid.org/", "orcid.org/")


def _check_digit(digits: str) -> str:
    """The last character of an ORCID iD, from the first fifteen digits (ISO 7064, 11-2).

    Args:
        digits: The fifteen digits.

    Returns:
        ``0``-``9`` or ``X``.

    Examples:
        >>> _check_digit("000000021825009")
        '7'
    """
    total = 0
    for digit in digits:
        total = (total + int(digit)) * 2
    result = (12 - total % 11) % 11
    return "X" if result == 10 else str(result)


def normalize_orcid(value: str) -> str:
    """An ORCID iD as it is kept: ``0000-0002-1825-0097``, without the address of orcid.org.

    Args:
        value: What was written: the iD, with or without hyphens, or its address.

    Returns:
        The iD.

    Raises:
        ValueError: it is not an ORCID iD, or its check digit is wrong.

    Examples:
        >>> normalize_orcid("https://orcid.org/0000-0002-1825-0097")
        '0000-0002-1825-0097'
        >>> normalize_orcid(" 0000000218250097 ")
        '0000-0002-1825-0097'
        >>> normalize_orcid("0000-0002-1694-233x")
        '0000-0002-1694-233X'
    """
    text = value.strip()
    for prefix in _PREFIXES:
        if text.lower().startswith(prefix):
            text = text[len(prefix):]
            break
    match = _ORCID.match(text.upper())
    if not match:
        raise ValueError(f"{value!r} is not an ORCID iD (four groups of four digits, like 0000-0002-1825-0097)")
    digits = "".join(match.groups())
    if _check_digit(digits[:15]) != digits[15]:
        raise ValueError(f"{value!r} is not a valid ORCID iD: its last character is wrong")
    return "-".join(digits[i:i + 4] for i in range(0, 16, 4))


def orcid_url(orcid: str) -> str:
    """The address of an ORCID iD, which is how CITATION.cff writes it.

    Args:
        orcid: The iD, as ``normalize_orcid`` gives it.

    Returns:
        The address.

    Examples:
        >>> orcid_url("0000-0002-1825-0097")
        'https://orcid.org/0000-0002-1825-0097'
    """
    return f"https://orcid.org/{orcid}"
