"""An AI model of a folder or a zip: a working copy for the session and its model.yaml."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.application.card_source import resolve_card_source
from wildintel_publisher.modules.products.domain.envelope import AI_MODEL
from wildintel_publisher.modules.products.domain.ports import ModelFolders, ModelService
from wildintel_publisher.modules.sessions.domain.ports import SessionsService


class ModelUseCases(ModelService):
    """The models on disk, with the working copy in a session. See ``ModelService``."""

    def __init__(self, folders: ModelFolders, sessions: SessionsService) -> None:
        """Puts the use cases together.

        Args:
            folders: The models on disk.
            sessions: The sessions.
        """
        self._folders, self._sessions = folders, sessions

    def resolve_source(self, path: str, *, task_id: str | None = None) -> dict[str, Any]:
        """See ``ModelService.resolve_source``."""
        return resolve_card_source(self._folders, self._sessions, AI_MODEL, path, task_id=task_id)

    def read_card(self, input_dir: Path) -> dict[str, Any]:
        """See ``ModelService.read_card``."""
        return {"card": self._folders.read_card(input_dir), "weights": self._folders.weights(input_dir)}

    def update_card(self, input_dir: Path, card: Any) -> None:
        """See ``ModelService.update_card``."""
        self._folders.write_card(input_dir, card)
