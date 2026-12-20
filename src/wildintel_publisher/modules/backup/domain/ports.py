"""The contract of the backups (BackupService) and its ports: the zip file and what can be kept in it."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from wildintel_publisher.shared.documents import Document


class BackupService(ABC):
    """All that the module of the backups offers."""

    @abstractmethod
    def create(self, *, reports: bool) -> tuple[str, bytes]:
        """Makes a backup of the configs and the record of publications.

        Args:
            reports: Whether the reports go too.

        Returns:
            The name of the file and its content.
        """

    @abstractmethod
    def read(self, data: bytes) -> Document:
        """What a backup holds, and what of it is already here. Nothing is written.

        Args:
            data: The file.

        Returns:
            ``manifest``; ``items`` (``kind``, ``id``, ``name``, ``here``) and ``missing_folders`` (``title``, ``path``)
            for the records whose source folder is not in this computer.

        Raises:
            BackupError: it is not a backup that can be restored.
        """

    @abstractmethod
    def restore(self, data: bytes, *, replace: bool) -> Document:
        """Adds what a backup holds and is not here.

        All of it is checked before anything is written, and what was written is undone if it stops half way.

        Args:
            data: The file.
            replace: Whether what is here is replaced too. Secrets and folders of this computer are kept anyway.

        Returns:
            ``summary`` (by kind: ``added``, ``replaced``, ``kept``) and ``missing_folders``.

        Raises:
            BackupError: it cannot be restored; nothing is left changed.
        """


class Archives(ABC):
    """The zip file."""

    @abstractmethod
    def pack(self, files: dict[str, Document]) -> bytes:
        """Writes a zip of JSON files.

        Args:
            files: Each content by its name.

        Returns:
            The zip.
        """

    @abstractmethod
    def unpack(self, data: bytes) -> dict[str, Document]:
        """Reads a zip of JSON files.

        Args:
            data: The zip.

        Returns:
            Each content by its name.

        Raises:
            BackupError: it is not one, or it is too big.
        """


class Kept(ABC):
    """One kind of what a backup holds, as it is kept here."""

    @abstractmethod
    def all(self) -> dict[str, Document]:
        """Everything of the kind that is here.

        Returns:
            Each content by its id, as it goes in a backup: with no secret.
        """

    @abstractmethod
    def name(self, item_id: str, content: Document) -> str:
        """What the person calls an item.

        Args:
            item_id: Its id.
            content: Its content.

        Returns:
            The name.
        """

    @abstractmethod
    def check(self, item_id: str, content: Document) -> None:
        """Says whether an item can be put here.

        Args:
            item_id: Its id.
            content: Its content.

        Raises:
            BackupError: it cannot.
        """

    @abstractmethod
    def put(self, item_id: str, content: Document) -> Callable[[], None]:
        """Writes an item, over the one with its id if there is one.

        Args:
            item_id: Its id.
            content: Its content.

        Returns:
            What undoes it.
        """
