"""The contract of the record of publications, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Optional
from wildintel_publisher.shared.documents import Document


class PublicationsService(ABC):
    """What has been published, kept so that a new version does not start from scratch."""

    @abstractmethod
    def list_records(self) -> list[Document]:
        """Every record.

        Returns:
            Them, the last updated first.
        """

    @abstractmethod
    def get_record(self, record_id: str) -> Document:
        """One record.

        Args:
            record_id: Its id.

        Returns:
            It.

        Raises:
            KeyError: there is none.
        """

    @abstractmethod
    def check_record(self, record: Document) -> None:
        """Says whether something is a record that can be kept, without keeping it.

        Args:
            record: What would be kept.

        Raises:
            ValueError: it is not.
        """

    @abstractmethod
    def put_record(self, record: Document) -> None:
        """Keeps a record as it is, over the one with its id if there is one: for what comes from a backup.

        Args:
            record: The record.

        Raises:
            ValueError: it is not a record.
        """

    @abstractmethod
    def forget(self, record_id: str) -> None:
        """Removes a record. What it speaks of stays published.

        Args:
            record_id: Its id; nothing happens if there is none.
        """

    @abstractmethod
    def note_source_values(self, session_id: str, section: str, fields: Document) -> None:
        """Keeps in a session what the source says, before the user's edits are written over it.

        Only the first time for each section: later calls would read what was edited.

        Args:
            session_id: The session.
            section: ``datapackage``, ``data_yaml`` or ``metadata``.
            fields: As read from the product; of ``metadata``, only those being edited.
        """

    @abstractmethod
    def note_checks(self, session_id: str, strictness: dict[str, str]) -> None:
        """Keeps how strict each check of a session was, to run them the same way the next time.

        Args:
            session_id: The session.
            strictness: ``skip``, ``warn`` or ``must`` by check.
        """

    @abstractmethod
    def link_session(self, session_id: str, record_id: str | None) -> None:
        """Says whether a session prepares a new version of a record.

        Args:
            session_id: The session.
            record_id: The record, or None if it does not.
        """

    @abstractmethod
    def record_publication(
        self, session_id: str, input_dir: Path, configs: list[Document], statuses: dict[str, Document], *, version: str | None = None,
        primary_doi_source: str | None = None,
    ) -> Optional[str]:
        """Writes what a run published, in the record it follows or in a new one.

        Args:
            session_id: The session of the run, which says the source and the user's edits.
            input_dir: The product as published.
            configs: The configuration of each repository.
            statuses: The state of each one; only those done are recorded.
            primary_doi_source: The main DOI of the run.
            version: The version of the run; the product's own by default.

        Returns:
            The id of the record, or None if nothing was released.
        """

    @abstractmethod
    def add_published(self, product_type: str, found: Document) -> Document:
        """Makes the record of something published before there were records.

        Neither its source nor the changes made then are known.

        Args:
            product_type: The type of the product.
            found: What looking for a previous version gave: ``title``, ``version``, ``hfh``, ``zenodo``, ``b2share``, ``gbif``.

        Returns:
            The record.

        Raises:
            InvalidRequest: nothing was found, or it has a record already.
        """

    @abstractmethod
    def apply_changes(self, record_id: str, section: str, fields: Document) -> Document:
        """The user's changes of a record over what the source gives now.

        Args:
            record_id: The record.
            section: ``datapackage``, ``data_yaml`` or ``metadata``.
            fields: As read from the product now.

        Returns:
            ``values`` to apply and ``conflicts``, where the source changed what the user had edited.

        Raises:
            KeyError: there is no such record.
        """

    @abstractmethod
    def compare(self, record_id: str, input_dir: Path) -> Document:
        """What a product holds beside what the last version of its record held.

        Counts only: equal counts do not mean that nothing changed.

        Args:
            record_id: The record.
            input_dir: The product.

        Returns:
            ``previous_version``, ``previous`` and ``current``.

        Raises:
            KeyError: there is no such record.
        """


class RecordStore(ABC):
    """Where the records are kept."""

    @abstractmethod
    def all(self) -> list[Document]:
        """Every record that can be read.

        Returns:
            Them.
        """

    @abstractmethod
    def get(self, record_id: str) -> Optional[Document]:
        """One record.

        Args:
            record_id: Its id.

        Returns:
            It, or None.
        """

    @abstractmethod
    def check(self, record: Document) -> None:
        """Says whether a record can be written.

        Args:
            record: The record.

        Raises:
            ValueError: it cannot.
        """

    @abstractmethod
    def save(self, record: Document) -> None:
        """Writes a record whole or not at all.

        Args:
            record: The record, with its id.
        """

    @abstractmethod
    def delete(self, record_id: str) -> None:
        """Removes a record, if there is one.

        Args:
            record_id: Its id.
        """

    @abstractmethod
    def new_id(self) -> str:
        """An id no record has.

        Returns:
            It.
        """


class ProductFacts(ABC):
    """What the record reads of a product."""

    @abstractmethod
    def metadata(self, input_dir: Path) -> Document:
        """Its metadata.

        Args:
            input_dir: The product.

        Returns:
            It; empty if it cannot be read.
        """

    @abstractmethod
    def fields(self, input_dir: Path, section: str) -> Document:
        """The fields of a section as the product has them.

        Args:
            input_dir: The product.
            section: ``datapackage``, ``data_yaml`` or ``metadata``.

        Returns:
            Them; empty if they cannot be read.
        """

    @abstractmethod
    def counts(self, input_dir: Path, product_type: str) -> dict[str, int]:
        """How much a product holds.

        Args:
            input_dir: The product.
            product_type: Its type.

        Returns:
            A number by what is counted; empty if nothing is.
        """
