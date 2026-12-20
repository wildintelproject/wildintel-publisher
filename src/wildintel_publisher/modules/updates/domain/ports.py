"""What the app asks about its own versions."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any
from wildintel_publisher.shared.documents import Document


class ReleasesUnavailable(RuntimeError):
    """The published releases cannot be read: offline, GitHub's rate limit..."""


class UpdatesService(ABC):
    """The version that runs, and whether there is a newer one."""

    @abstractmethod
    def current_version(self) -> str:
        """The installed version.

        Returns:
            It, or ``dev`` when the app runs from its sources.
        """

    @abstractmethod
    def check_for_update(self) -> Document:
        """Whether a newer release of the web app exists.

        Returns:
            {"current", "latest", "update_available", "release_url", "download_url", "error"}. "error" says it could not
            be found out, which is not the same as being up to date.
        """


class Releases(ABC):
    """Where the versions of the app are read."""

    @abstractmethod
    def current(self) -> str:
        """The installed version.

        Returns:
            It, or ``dev``.
        """

    @abstractmethod
    def system(self) -> str:
        """The system the app runs on.

        Returns:
            As ``platform.system()`` says it.
        """

    @abstractmethod
    def published(self) -> list[Document]:
        """The latest releases of the project.

        Returns:
            As GitHub gives them.

        Raises:
            ReleasesUnavailable: they cannot be read.
        """
