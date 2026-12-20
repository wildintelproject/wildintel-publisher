"""The contract of the sessions (SessionsService) and its port: where they are kept."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path
from typing import Any
from wildintel_publisher.shared.documents import Document


class InvalidSessionId(ValueError):
    """Not the id of a session: it could name a folder outside the sessions folder."""


class SessionsService(ABC):
    """All that the module of the sessions offers. See ``domain.manifest`` for what a session is."""

    @abstractmethod
    def new_task_id(self) -> str:
        """The id of a new session; nothing is written yet.

        Returns:
            The id.

        Example::

            task_id = sessions.new_task_id()
        """

    @abstractmethod
    def session_dir(self, task_id: str) -> Path:
        """The folder of a session, whether it exists or not.

        Args:
            task_id: The session.

        Returns:
            The folder.

        Raises:
            InvalidSessionId: It is not the id of a session.

        Example::

            output = sessions.session_dir(task_id) / "package"
        """

    @abstractmethod
    def read_manifest(self, task_id: str) -> Document | None:
        """The manifest of a session.

        Args:
            task_id: The session.

        Returns:
            The manifest; None if there is none that can be read, or it is not the id of a session.

        Example::

            (sessions.read_manifest(task_id) or {}).get("phase")
        """

    @abstractmethod
    def write_manifest(self, task_id: str, manifest: Document) -> None:
        """Writes the manifest whole.

        Args:
            task_id: The session.
            manifest: The manifest. It must hold no secrets.

        Raises:
            InvalidSessionId: It is not the id of a session.

        Example::

            sessions.write_manifest(task_id, {**manifest, "phase": "done"})
        """

    @abstractmethod
    def write_fetch_phase(
        self, task_id: str, *, product_type: str, source_type: str, fetch: Document, status: str, error: str | None,
    ) -> None:
        """Creates or updates a session with how the fetch of its source goes.

        Args:
            task_id: The session.
            product_type: The type of the product.
            source_type: The type of its source.
            fetch: What the fetch was asked. It must hold no secrets.
            status: How it goes.
            error: Why it failed, if it did.

        Raises:
            InvalidSessionId: It is not the id of a session.

        Example::

            sessions.write_fetch_phase(task_id, product_type="yolo", source_type="local", fetch={}, status="done", error=None)
        """

    @abstractmethod
    def write_preprocessing_phase(self, task_id: str, *, status: str, error: str | None, choices: Document) -> None:
        """Updates a session with how its preprocessing went. Nothing is done if there is no such session.

        Args:
            task_id: The session.
            status: How it goes.
            error: Why it failed, if it did.
            choices: What was chosen for it.

        Example::

            sessions.write_preprocessing_phase(task_id, status="done", error=None, choices={})
        """

    @abstractmethod
    def list_sessions(self) -> list[Document]:
        """The unfinished sessions. A finished one still there is removed.

        Returns:
            Their manifests.

        Example::

            [s["task_id"] for s in sessions.list_sessions()]
        """

    @abstractmethod
    def claim(self, task_id: str) -> Callable[[], None]:
        """Takes a session for a work that writes in it, so that no other starts on it, here or in another instance of the app.

        It does not wait. The claim ends when it is released, or with the process that made it. What is not the id of a session has
        nothing to claim.

        Args:
            task_id: The session.

        Returns:
            What releases it; calling it twice does nothing the second time.

        Raises:
            AlreadyRunning: it is claimed.

        Example::

            release = sessions.claim(task_id)
            release()
        """

    @abstractmethod
    def discard_session(self, task_id: str) -> None:
        """Removes a session for good, if it is there. What is not the id of a session is ignored.

        Args:
            task_id: The session.

        Raises:
            AlreadyRunning: it is claimed: a work is writing in it.

        Example::

            sessions.discard_session(task_id)
        """


class KeptSessions(ABC):
    """Where the sessions are kept."""

    @abstractmethod
    def folder(self, task_id: str) -> Path:
        """The folder of a session.

        Args:
            task_id: The session.

        Returns:
            The folder, whether it exists or not.

        Example::

            kept.folder(task_id)
        """

    @abstractmethod
    def ids(self) -> list[str]:
        """What is kept.

        Returns:
            The ids, in order.

        Example::

            kept.ids()
        """

    @abstractmethod
    def read(self, task_id: str) -> Document | None:
        """The manifest of a session.

        Args:
            task_id: The session.

        Returns:
            The manifest, or None if there is none that can be read.

        Example::

            kept.read(task_id)
        """

    @abstractmethod
    def write(self, task_id: str, manifest: Document) -> None:
        """Writes the manifest, whole or not at all.

        Args:
            task_id: The session.
            manifest: The manifest.

        Example::

            kept.write(task_id, manifest)
        """

    @abstractmethod
    def lock(self, task_id: str) -> Callable[[], None] | None:
        """Locks a session against every process, without waiting.

        Args:
            task_id: The session.

        Returns:
            What unlocks it, or None if it is locked already.

        Example::

            unlock = kept.lock(task_id)
        """

    @abstractmethod
    def remove(self, task_id: str) -> None:
        """Removes a session, if it is there.

        Args:
            task_id: The session.

        Example::

            kept.remove(task_id)
        """
