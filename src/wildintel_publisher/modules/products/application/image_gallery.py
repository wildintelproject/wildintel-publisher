"""An image gallery of a folder or a zip: a working copy for the session and its gallery.yaml."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.application.card_source import resolve_card_source
from wildintel_publisher.modules.products.domain.envelope import IMAGE_GALLERY
from wildintel_publisher.modules.products.domain.ports import GalleryFolders, GalleryService
from wildintel_publisher.modules.sessions.domain.ports import SessionsService


class GalleryUseCases(GalleryService):
    """The galleries on disk, with the working copy in a session. See ``GalleryService``."""

    def __init__(self, folders: GalleryFolders, sessions: SessionsService) -> None:
        """Puts the use cases together.

        Args:
            folders: The galleries on disk.
            sessions: The sessions.
        """
        self._folders, self._sessions = folders, sessions

    def resolve_source(self, path: str, *, task_id: str | None = None) -> dict[str, Any]:
        """See ``GalleryService.resolve_source``."""
        return resolve_card_source(self._folders, self._sessions, IMAGE_GALLERY, path, task_id=task_id)

    def read_card(self, input_dir: Path) -> dict[str, Any]:
        """See ``GalleryService.read_card``."""
        return {"card": self._folders.read_card(input_dir), "images": self._folders.summary(input_dir)}

    def update_card(self, input_dir: Path, card: Any) -> None:
        """See ``GalleryService.update_card``."""
        self._folders.write_card(input_dir, card)

    def read_catalog(self, input_dir: Path) -> dict[str, Any]:
        """See ``GalleryService.read_catalog``."""
        return self._folders.read_catalog(input_dir)

    def update_catalog(self, input_dir: Path, rows: list[dict[str, str]]) -> None:
        """See ``GalleryService.update_catalog``."""
        self._folders.write_catalog(input_dir, rows)
