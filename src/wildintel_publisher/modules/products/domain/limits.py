"""The limits a repository puts on a record: its weight, its number of files and the weight of each."""
from __future__ import annotations

from typing import Optional

from wildintel_publisher.shared.errors import LimitExceeded

GB = 1000 ** 3  # a repository's "50 GB" — the decimal one, which is also the stricter reading


def gb_to_bytes(gb: Optional[float]) -> Optional[int]:
    return round(gb * GB) if gb else None


def check_limits(
    files: list[tuple[str, int]], *, repository: str, max_record_bytes: Optional[int], max_files: Optional[int],
    max_file_bytes: Optional[int],
) -> None:
    """Raises RuntimeError if the (name, size) `files` of a record break the repository's limits (None: not limited)."""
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
