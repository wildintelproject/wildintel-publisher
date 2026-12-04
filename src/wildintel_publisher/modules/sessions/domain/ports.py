"""The contract of the sessions (SessionsService) and its port: where they are kept."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class InvalidSessionId(ValueError):
    """Not the id of a session: it could name a folder outside the sessions folder."""


class SessionsService(ABC):
    """All that the module of the sessions offers. See domain.manifest for what a session is."""

    @abstractmethod
    def new_task_id(self) -> str:
        """The id of a new session."""

    @abstractmethod
    def session_dir(self, task_id: str) -> Path:
        """The folder of a session, whether it exists or not.

        Raises:
            InvalidSessionId: it is not the id of a session.
        """

    @abstractmethod
    def read_manifest(self, task_id: str) -> dict[str, Any] | None:
        """The manifest of a session, or None if there is none that can be read."""

    @abstractmethod
    def write_manifest(self, task_id: str, manifest: dict[str, Any]) -> None:
        """Writes the manifest whole. It must hold no secrets.

        Raises:
            InvalidSessionId: it is not the id of a session.
        """

    @abstractmethod
    def write_fetch_phase(
        self, task_id: str, *, product_type: str, source_type: str, fetch: dict, status: str, error: str | None,
    ) -> None:
        """Creates or updates a session with how the fetch of its source goes. `fetch` must hold no secrets."""

    @abstractmethod
    def write_preprocessing_phase(self, task_id: str, *, status: str, error: str | None, choices: dict) -> None:
        """Updates a session with how its preprocessing went. Nothing is done if there is no such session."""

    @abstractmethod
    def list_sessions(self) -> list[dict[str, Any]]:
        """The manifests of every unfinished session; a finished one still there is removed."""

    @abstractmethod
    def discard_session(self, task_id: str) -> None:
        """Removes a session for good, if it is there."""


class KeptSessions(ABC):
    """Where the sessions are kept."""

    @abstractmethod
    def folder(self, task_id: str) -> Path:
        """The folder of a session."""

    @abstractmethod
    def ids(self) -> list[str]:
        """The ids of what is kept, in order."""

    @abstractmethod
    def read(self, task_id: str) -> dict[str, Any] | None:
        """The manifest, or None if there is none that can be read."""

    @abstractmethod
    def write(self, task_id: str, manifest: dict[str, Any]) -> None:
        """Writes the manifest, whole or not at all."""

    @abstractmethod
    def remove(self, task_id: str) -> None:
        """Removes the session, if it is there."""
