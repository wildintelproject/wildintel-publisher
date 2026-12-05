"""The rules on a checksums file: one "<digest>  <path>" per line."""
from __future__ import annotations


def with_new_digests(text: str, digests: dict[str, str]) -> str:
    r"""The checksums with the digests of some files replaced.

    A file that was not listed is not added: what is patched after an export was always part of it.

    Args:
        text: The content of the checksums file.
        digests: The new digest of each path as listed.

    Returns:
        The new content.

    Examples:
        >>> with_new_digests("aa  README.md\nbb  data.zip\n", {"README.md": "cc", "new": "dd"})
        'cc  README.md\nbb  data.zip\n'
    """
    lines = []
    for line in text.splitlines():
        _, separator, path = line.partition("  ")
        lines.append(f"{digests[path]}  {path}" if separator and path in digests else line)
    return "\n".join(lines) + "\n"
