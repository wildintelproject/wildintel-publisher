"""ROR identifiers of the organizations of the authors."""
from __future__ import annotations

import re

_ROR = re.compile(r"^0[0-9a-hjkmnp-tv-z]{6}[0-9]{2}$")
_PREFIXES = ("https://ror.org/", "http://ror.org/", "ror.org/")


def normalize_ror(value: str) -> str:
    """A ROR identifier as it is kept: ``03yxnpp24``, without the address of ror.org.

    Args:
        value: What was written: the identifier or its address.

    Returns:
        The identifier.

    Raises:
        ValueError: it is not a ROR identifier (nine characters, the first a zero and the last two digits).

    Examples:
        >>> normalize_ror("https://ror.org/03yxnpp24")
        '03yxnpp24'
        >>> normalize_ror(" 03YXNPP24 ")
        '03yxnpp24'
        >>> normalize_ror("huelva")
        Traceback (most recent call last):
        ValueError: 'huelva' is not a ROR identifier (nine characters, like 03yxnpp24)
    """
    text = value.strip().lower().rstrip("/")
    for prefix in _PREFIXES:
        if text.startswith(prefix):
            text = text[len(prefix):]
            break
    if not _ROR.match(text):
        raise ValueError(f"{value!r} is not a ROR identifier (nine characters, like 03yxnpp24)")
    return text


def ror_url(ror: str) -> str:
    """The address of a ROR identifier.

    Args:
        ror: The identifier, as ``normalize_ror`` gives it.

    Returns:
        The address.

    Examples:
        >>> ror_url("03yxnpp24")
        'https://ror.org/03yxnpp24'
    """
    return f"https://ror.org/{ror}"
