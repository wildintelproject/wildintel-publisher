"""The limits a repository puts on a record: its weight, its number of files and the weight of each."""
from __future__ import annotations

from typing import Optional

from wildintel_publisher.shared.errors import LimitExceeded

GB = 1000 ** 3  # a repository's "50 GB" — the decimal one, which is also the stricter reading


def gb_to_bytes(gb: Optional[float]) -> Optional[int]:
    """A limit in GB as bytes.

    Args:
        gb: The limit, or None.

    Returns:
        Bytes, or None for no limit.

    Examples:
        >>> gb_to_bytes(50), gb_to_bytes(None)
        (50000000000, None)
    """
    return round(gb * GB) if gb else None


def check_limits(
    files: list[tuple[str, int]], *, repository: str, max_record_bytes: Optional[int], max_files: Optional[int],
    max_file_bytes: Optional[int],
) -> None:
    """Checks the files of a record against the limits of a repository.

    Args:
        files: (name, size) of each.
        repository: Its name, for the message.
        max_record_bytes: Of the whole record; None for no limit.
        max_files: Number of files; None for no limit.
        max_file_bytes: Of one file; None for no limit.

    Raises:
        LimitExceeded: a limit is passed.

    Examples:
        >>> check_limits([("a", 10)], repository="Zenodo", max_record_bytes=100, max_files=1, max_file_bytes=None)
    """
    if max_files is not None and len(files) > max_files:
        raise LimitExceeded(
            f"The {repository} record would hold {len(files)} files, over its limit of {max_files} per record."
        )
    if max_file_bytes is not None:
        name, size = max(files, key=lambda f: f[1], default=("", 0))
        if size > max_file_bytes:
            raise LimitExceeded(
                f"{name} is {size / GB:.2f} GB, over {repository}'s limit of {max_file_bytes / GB:.2f} GB per file."
            )
    total = sum(size for _, size in files)
    if max_record_bytes is not None and total > max_record_bytes:
        raise LimitExceeded(
            f"The {repository} record is {total / GB:.2f} GB, over its limit of {max_record_bytes / GB:.2f} GB per "
            "record — it cannot be published there however it is zipped; ask for a larger quota or use another repository."
        )
