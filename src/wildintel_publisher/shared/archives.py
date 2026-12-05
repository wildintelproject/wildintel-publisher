"""Extracting a zip that came from outside."""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from wildintel_publisher.shared.errors import InvalidProduct, NotEnoughSpace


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


def member_path(target: Path, name: str) -> Path:
    """Where the entry `name` of a zip goes inside `target`, for who writes the entries one by one.

    Args:
        target: The folder the entry belongs in.
        name: The name the zip gives it, which is not to be trusted: it may be absolute or climb with "..".

    Returns:
        The path of the file.

    Raises:
        InvalidProduct: the name leads outside `target`.
    """
    destination = target / name
    if not destination.resolve().is_relative_to(target.resolve()):
        raise InvalidProduct(f"The zip has an entry that would be written outside its folder: {name!r}.")
    return destination
