"""The language of a record, as the three letters Zenodo and DataCite take."""
from __future__ import annotations

import re

_THREE_LETTERS = re.compile(r"^[a-z]{3}$")
# The two-letter codes people write most; any other language is written with its three letters.
_TWO_TO_THREE = {
    "en": "eng", "es": "spa", "pt": "por", "fr": "fra", "de": "deu", "it": "ita", "ca": "cat", "gl": "glg", "eu": "eus",
    "nl": "nld", "pl": "pol", "ru": "rus", "zh": "zho", "ja": "jpn", "ar": "ara",
}


def normalize_language(value: str) -> str:
    """A language as it is kept: three lowercase letters (ISO 639-3), such as ``eng``.

    Args:
        value: What was written: three letters, or one of the usual two-letter codes.

    Returns:
        The three letters.

    Raises:
        ValueError: it is neither.

    Examples:
        >>> normalize_language("EN"), normalize_language(" spa "), normalize_language("cat")
        ('eng', 'spa', 'cat')
        >>> normalize_language("english")
        Traceback (most recent call last):
        ValueError: 'english' is not a language code (three letters ISO 639-3, like eng or spa)
    """
    text = value.strip().lower()
    if text in _TWO_TO_THREE:
        return _TWO_TO_THREE[text]
    if not _THREE_LETTERS.match(text):
        raise ValueError(f"{value!r} is not a language code (three letters ISO 639-3, like eng or spa)")
    return text
