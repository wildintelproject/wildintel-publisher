"""What the app asks of the user's computer: looking at folders and showing its dialogs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any
from wildintel_publisher.shared.documents import Document


class NativeDialogUnavailable(RuntimeError):
    """There is nothing here to open a dialog or a folder with."""
    pass


class FilesService(ABC):
    """The folders and dialogs the web app offers."""

    @abstractmethod
    def browse(self, path: str = "", *, zips: bool = False, ndjson: bool = False) -> Document:
        """What a folder holds.

        Args:
            path: The folder; one that is gone is corrected to the nearest one there is.
            zips: Whether zip files are listed too.
            ndjson: Whether NDJSON files are listed with them (only when ``zips``).

        Returns:
            The folder, its parent and what is in it.

        Raises:
            PermissionError: it cannot be read.
        """

    @abstractmethod
    def pick_directory(self, initial_path: str | None, title: str) -> str | None:
        """Asks for a folder with the dialog of the system.

        Args:
            initial_path: Where it starts.
            title: Its title.

        Returns:
            The folder; None if cancelled.

        Raises:
            NativeDialogUnavailable: there is no dialog here.
        """

    @abstractmethod
    def pick_zip(self, initial_path: str | None, title: str, *, ndjson: bool = False) -> str | None:
        """Asks for a zip file with the dialog of the system.

        Args:
            initial_path: Where it starts.
            title: Its title.
            ndjson: Whether an NDJSON file may be chosen too.

        Returns:
            The file; None if cancelled.

        Raises:
            NativeDialogUnavailable: there is no dialog here.
        """

    @abstractmethod
    def open_directory(self, path: str) -> bool:
        """Shows a folder in the file manager.

        Args:
            path: The folder.

        Returns:
            False if it is not a folder.

        Raises:
            NativeDialogUnavailable: there is no file manager here.
        """


class Desktop(ABC):
    """The port of the user's computer."""

    @abstractmethod
    def browse(self, path: str, *, zips: bool, ndjson: bool) -> Document:
        """See ``FilesService.browse``."""

    @abstractmethod
    def existing_folder(self, path: str) -> str | None:
        """The folder a text names.

        Args:
            path: The text.

        Returns:
            Its full path; None if it is not a folder.
        """

    @abstractmethod
    def pick_directory(self, initial_path: str | None, title: str) -> str | None:
        """See ``FilesService.pick_directory``."""

    @abstractmethod
    def pick_zip(self, initial_path: str | None, title: str, *, ndjson: bool) -> str | None:
        """See ``FilesService.pick_zip``."""

    @abstractmethod
    def show(self, folder: str) -> None:
        """Opens the file manager.

        Args:
            folder: An existing folder.

        Raises:
            NativeDialogUnavailable: there is none.
        """
