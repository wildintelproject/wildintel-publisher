"""What the text a YOLO dataset is given by stands for: a folder, a file (a zip, or an NDJSON) or the address of one."""
from __future__ import annotations

from urllib.parse import urlsplit

# The type of source of a session for each one; "archive" is the name a zip at an address already has.
SOURCE_TYPES = {"folder": "local", "zip": "zip", "url": "archive"}


def source_kind(text: str) -> str:
    """Which of the three a text is, by how it is written.

    Args:
        text: What was typed or chosen.

    Returns:
        ``url``, ``zip`` (a file, a zip or an NDJSON) or ``folder``.

    Examples:
        >>> source_kind("https://example.org/birds.zip"), source_kind("/data/Birds.ZIP"), source_kind("/data/birds")
        ('url', 'zip', 'folder')
        >>> source_kind("/data/birds.ndjson")
        'zip'
    """
    text = text.strip()
    if text.lower().startswith(("http://", "https://")):
        return "url"
    return "zip" if text.lower().endswith((".zip", ".ndjson")) else "folder"


def has_credentials(url: str) -> bool:
    """Whether an address carries a user or a password, which would end up written down.

    Args:
        url: The address.

    Returns:
        Whether it does.

    Examples:
        >>> has_credentials("https://me:secret@example.org/a.zip"), has_credentials("https://example.org/a.zip")
        (True, False)
    """
    parts = urlsplit(url)
    return bool(parts.username or parts.password)


def without_credentials(source: str) -> str:
    """A source as it is written down and answered: an address loses its user and password.

    Args:
        source: What was typed or chosen.

    Returns:
        It, without them.

    Examples:
        >>> without_credentials("https://me:secret@example.org/a.zip")
        'https://example.org/a.zip'
    """
    if source_kind(source) != "url" or not has_credentials(source):
        return source
    parts = urlsplit(source)
    return parts._replace(netloc=parts.netloc.rpartition("@")[2]).geturl()
