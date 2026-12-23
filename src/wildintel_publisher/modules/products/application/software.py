"""A software application of a folder or a zip: a working copy for the session."""
from __future__ import annotations

from typing import Any

from wildintel_publisher.modules.products.application.card_source import resolve_card_source
from wildintel_publisher.modules.products.domain.envelope import SOFTWARE
from wildintel_publisher.modules.products.domain.ports import SoftwareFolders, SoftwareService
from wildintel_publisher.modules.sessions.domain.ports import SessionsService


class SoftwareUseCases(SoftwareService):
    """The applications on disk, with the working copy in a session. See ``SoftwareService``."""

    def __init__(self, folders: SoftwareFolders, sessions: SessionsService) -> None:
        """Puts the use cases together.

        Args:
            folders: The applications on disk.
            sessions: The sessions.
        """
        self._folders, self._sessions = folders, sessions

    def resolve_source(self, path: str, *, task_id: str | None = None) -> dict[str, Any]:
        """See ``SoftwareService.resolve_source``."""
        return resolve_card_source(self._folders, self._sessions, SOFTWARE, path, task_id=task_id)
