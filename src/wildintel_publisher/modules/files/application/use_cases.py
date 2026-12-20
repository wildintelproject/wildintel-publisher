"""The folders and dialogs the web app offers."""
from __future__ import annotations

from typing import Any

from wildintel_publisher.modules.files.domain.ports import Desktop, FilesService


class FilesUseCases(FilesService):
    """``FilesService`` over the user's computer."""

    def __init__(self, desktop: Desktop) -> None:
        """Sets up the use cases.

        Args:
            desktop: The user's computer.
        """
        self._desktop = desktop

    def browse(self, path: str = "", *, zips: bool = False, ndjson: bool = False) -> dict[str, Any]:
        """See ``FilesService.browse``."""
        return self._desktop.browse(path, zips=zips, ndjson=ndjson)

    def pick_directory(self, initial_path: str | None, title: str) -> str | None:
        """See ``FilesService.pick_directory``."""
        return self._desktop.pick_directory(initial_path, title)

    def pick_zip(self, initial_path: str | None, title: str, *, ndjson: bool = False) -> str | None:
        """See ``FilesService.pick_zip``."""
        return self._desktop.pick_zip(initial_path, title, ndjson=ndjson)

    def open_directory(self, path: str) -> bool:
        """See ``FilesService.open_directory``."""
        folder = self._desktop.existing_folder(path)
        if folder is None:
            return False
        self._desktop.show(folder)
        return True
