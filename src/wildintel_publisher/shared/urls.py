"""Addresses without what must never be written or shown: the user and password some carry."""
from __future__ import annotations

import re

_SCHEME = re.compile(r"^([A-Za-z][\w+.-]*)://(.*)$", re.DOTALL)
# An address with credentials inside a longer text: any user on the web, a user and a password elsewhere.
_IN_TEXT = re.compile(r"""\bhttps?://[^\s/"'<>?#]+@|\b[A-Za-z][\w+.-]*://[^\s/"'<>?#:@]+:[^\s/"'<>?#]+@""")


def public_url(url: str) -> str:
    """An address without the user and password a clone may have in it, which must never reach a record.

    The user of an ``ssh`` address, without a password, is not a secret and stays.

    Args:
        url: The address.

    Returns:
        It, without ``user:token@``.

    Examples:
        >>> public_url("https://user:secret@github.com/o/r.git")
        'https://github.com/o/r.git'
        >>> public_url("https://user:pa@ss@host/r"), public_url("https://user:pa/ss@host/r")
        ('https://host/r', 'https://host/r')
        >>> public_url("ssh://git@host/r"), public_url("ssh://u:secret@host/r"), public_url("git@host:o/r.git")
        ('ssh://git@host/r', 'ssh://host/r', 'git@host:o/r.git')
        >>> public_url("https://medium.com/@someone")
        'https://medium.com/@someone'
    """
    match = _SCHEME.match(url)
    if not match:
        return url
    scheme, rest = match.groups()
    authority = re.split(r"[/?#]", rest, maxsplit=1)[0]
    if "@" in authority:
        end = authority.rfind("@")
    elif not authority.startswith("[") and re.search(r":(?!\d*$)", authority) and "@" in rest:
        end = rest.rfind("@")  # a password with a "/" in it
    else:
        return url
    if scheme.lower() not in ("http", "https") and ":" not in rest[:end]:
        return url
    return f"{scheme}://{rest[end + 1:]}"


def has_credentials(text: str) -> bool:
    """Whether a text holds an address with a user or a password.

    Args:
        text: The text.

    Returns:
        True if it does.

    Examples:
        >>> has_credentials("repository: https://token@github.com/o/r"), has_credentials("see https://medium.com/@someone")
        (True, False)
        >>> has_credentials("url: ssh://git@host/r")
        False
    """
    return _IN_TEXT.search(text) is not None
