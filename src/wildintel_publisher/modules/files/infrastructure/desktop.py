"""The user's computer."""
from __future__ import annotations

from typing import Any

from wildintel_publisher.modules.files.domain.ports import Desktop
from wildintel_publisher.modules.files.infrastructure import folder_browser, native_dialog


class LocalDesktop(Desktop):
    """``Desktop`` on this machine."""

    def browse(self, path: str, *, zips: bool, ndjson: bool) -> dict[str, Any]:
        """See ``Desktop.browse``."""
        return folder_browser.browse(path, zips=zips, ndjson=ndjson)

    def existing_folder(self, path: str) -> str | None:
        """See ``Desktop.existing_folder``."""
        folder = folder_browser.existing_folder(path)
        return None if folder is None else str(folder)

    def pick_directory(self, initial_path: str | None, title: str) -> str | None:
        """See ``Desktop.pick_directory``."""
        return native_dialog.pick_directory(initial_path, title)

    def pick_zip(self, initial_path: str | None, title: str, *, ndjson: bool) -> str | None:
        """See ``Desktop.pick_zip``."""
        return native_dialog.pick_zip(initial_path, title, ndjson=ndjson)

    def show(self, folder: str) -> None:
        """See ``Desktop.show``."""
        native_dialog.open_directory(folder)
