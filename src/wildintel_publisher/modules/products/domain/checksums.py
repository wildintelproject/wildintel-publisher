"""The rules on a checksums file: one "<digest>  <path>" per line."""
from __future__ import annotations


def with_new_digests(text: str, digests: dict[str, str]) -> str:
    """The checksums with the digests of some files replaced.

    A file that was not listed is not added: what is patched after an export was always part of it.

    Args:
        text: The content of the checksums file.
        digests: {path as listed: its new digest}.

    Returns:
        The new content.
    """
    lines = []
    for line in text.splitlines():
        _, separator, path = line.partition("  ")
        lines.append(f"{digests[path]}  {path}" if separator and path in digests else line)
    return "\n".join(lines) + "\n"
