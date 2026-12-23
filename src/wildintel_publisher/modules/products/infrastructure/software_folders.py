"""SoftwareFolders on disk (see software_adapter)."""
from __future__ import annotations

import shutil
from pathlib import Path

from wildintel_publisher.modules.products.domain.ports import SoftwareFolders
from wildintel_publisher.modules.products.infrastructure import yolo_archives
from wildintel_publisher.modules.products.infrastructure.software_adapter import CITATION_CFF_FILENAME
from wildintel_publisher.shared.errors import InvalidProduct


def software_folder(extracted: Path) -> Path:
    """The folder of the application inside an extracted zip: its root, or the only folder it holds.

    Args:
        extracted: Where the zip was extracted.

    Returns:
        The folder with ``CITATION.cff``.

    Raises:
        InvalidProduct: there is no ``CITATION.cff`` in either place.
    """
    if (extracted / CITATION_CFF_FILENAME).is_file():
        return extracted
    folders = [p for p in extracted.iterdir() if p.is_dir() and p.name != "__MACOSX" and not p.name.startswith(".")]
    if len(folders) == 1 and (folders[0] / CITATION_CFF_FILENAME).is_file():
        return folders[0]
    raise InvalidProduct(f"The zip has no {CITATION_CFF_FILENAME} at its root, nor inside a single folder.")


class DiskSoftwareFolders(SoftwareFolders):
    """``SoftwareFolders`` on disk."""

    def extract_source(self, source: str, target: Path) -> Path:
        """See ``SoftwareFolders.extract_source``."""
        return yolo_archives.extract_source(source, target, find=software_folder)

    def create_working_copy(self, source: Path, target: Path) -> Path:
        """See ``SoftwareFolders.create_working_copy``."""
        if not source.is_dir():
            raise InvalidProduct(f"{source} does not exist or is not a folder.")
        if not (source / CITATION_CFF_FILENAME).is_file():
            raise InvalidProduct(
                f"{source} has no {CITATION_CFF_FILENAME} — a software application must provide one at its root "
                "(see https://citation-file-format.github.io/), used as the source of its title, description, version, license and authors."
            )
        shutil.rmtree(target, ignore_errors=True)  # only the copy of an earlier attempt
        # A copy, with its .git if it has one: the app writes metadata.json there and may move it to the tag of the version.
        shutil.copytree(source, target, symlinks=True)
        return target
