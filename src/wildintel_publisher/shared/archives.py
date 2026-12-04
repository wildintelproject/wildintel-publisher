"""Extracting a zip that came from outside."""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from wildintel_publisher.shared.errors import NotEnoughSpace


def extract_all(archive: zipfile.ZipFile, destination: Path) -> None:
    """Extracts everything, after checking that it fits: a zip may hold far more than it weighs.

    The sizes are the ones the zip declares, which `zipfile` does not read beyond. There is no limit of its own: a
    dataset of camera traps may well take many GB.

    Args:
        archive: The open zip.
        destination: An existing folder.

    Raises:
        NotEnoughSpace: what the zip holds is bigger than the free space; nothing is written.
    """
    needed = sum(entry.file_size for entry in archive.infolist())
    free = shutil.disk_usage(destination).free
    if needed > free:
        raise NotEnoughSpace(
            f"Not enough disk space to extract the zip: it needs {needed / 1e9:.1f} GB and {destination} has "
            f"{free / 1e9:.1f} GB free."
        )
    archive.extractall(destination)
