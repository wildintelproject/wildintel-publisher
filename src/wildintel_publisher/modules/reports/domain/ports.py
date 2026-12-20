"""The contract of the reports (ReportsService), what it refuses, and its port: where they are kept."""
from __future__ import annotations

import builtins
from abc import ABC, abstractmethod
from collections.abc import Iterable
from pathlib import Path
from wildintel_publisher.shared.documents import Document


class ReportError(ValueError):
    """A report that isn't there, or isn't a report's id — reported to the user."""


class BadFormat(ValueError):
    """A format a report can't be had as: it is json or csv."""


class ReportsService(ABC):
    """All that the module of the reports offers."""

    @abstractmethod
    def list(self) -> builtins.list[Document]:
        """What each report says of itself, without its entries.

        Returns:
            Newest first.

        Example::

            [r["id"] for r in reports.list()]
        """

    @abstractmethod
    def read(self, report_id: str) -> Document:
        """A report, whole.

        Args:
            report_id: The report.

        Returns:
            The report.

        Raises:
            ReportError: It is not the id of a report, or there is none.

        Example::

            reports.read(report_id)["entries"]
        """

    @abstractmethod
    def as_file(self, report_id: str, fmt: str) -> tuple[str, str]:
        """A report to download.

        Args:
            report_id: The report.
            fmt: ``json`` (the report itself) or ``csv`` (a row for each entry).

        Returns:
            The body and its media type.

        Raises:
            ReportError: There is no such report.
            BadFormat: It is not one of those formats.

        Example::

            body, media_type = reports.as_file(report_id, "csv")
        """

    @abstractmethod
    def check(self, report: Document) -> None:
        """Says whether something is a report that can be kept, without keeping it.

        Args:
            report: What would be kept.

        Raises:
            ReportError: it is not.

        Example::

            reports.check(report)
        """

    @abstractmethod
    def put(self, report: Document) -> None:
        """Keeps a report under the id it has, over the one with it if there is one: for what comes from a backup.

        Args:
            report: The report.

        Raises:
            ReportError: it is not a report.
            OSError: it cannot be written.

        Example::

            reports.put(report)
        """

    @abstractmethod
    def delete(self, report_id: str) -> None:
        """Removes a report.

        Args:
            report_id: The report.

        Raises:
            ReportError: There is no such report.

        Example::

            reports.delete(report_id)
        """

    @abstractmethod
    def delete_older_than(self, days: int) -> int:
        """Removes the old reports.

        Args:
            days: How many days a report is kept.

        Returns:
            How many were removed.

        Example::

            reports.delete_older_than(90)
        """

    @abstractmethod
    def save_validation(self, source: Path, product_type: str, *, error: str | None, warnings: Iterable[str] = ()) -> str | None:
        """Keeps the report of validating a product.

        Args:
            source: The folder of the product.
            product_type: The type of the product.
            error: Why it failed; None if it passed.
            warnings: Its warnings.

        Returns:
            The id of the report; None if it could not be kept.

        Example::

            reports.save_validation(source, "camtrapdp", error=None)
        """

    @abstractmethod
    def save_checks(self, source: Path, product_type: str, structure: builtins.list[Document], deep: builtins.list[Document]) -> str | None:
        """Keeps the report of the checks of a dataset.

        Args:
            source: The folder of the dataset.
            product_type: The type of the product.
            structure: The structural checks.
            deep: The deeper checks.

        Returns:
            The id of the report; None if it could not be kept.

        Example::

            reports.save_checks(source, "yolo", structure, deep)
        """

    @abstractmethod
    def save_publication(
        self, title: str, repos: dict[str, Document], *, source_dir: str | None, product_type: str | None, dry_run: bool,
        error: str | None = None,
    ) -> str | None:
        """Keeps the report of one publication.

        Args:
            title: Its title.
            repos: The status of each repository.
            source_dir: The folder of the product.
            product_type: The type of the product.
            dry_run: Whether nothing was uploaded.
            error: What stopped the run.

        Returns:
            The id of the report; None if it could not be kept.

        Example::

            reports.save_publication("My dataset", repos, source_dir=None, product_type="yolo", dry_run=True)
        """


class KeptReports(ABC):
    """Where the reports are kept."""

    @abstractmethod
    def keep(self, report: Document, kind: str, name: str) -> str:
        """Keeps a report under a new id, never overwriting another.

        Args:
            report: The report.
            kind: Its kind.
            name: What the id ends with.

        Returns:
            The id, which is also kept in the report.

        Raises:
            OSError: It cannot be written.

        Example::

            kept.keep(report, "validation", "dona")
        """

    @abstractmethod
    def put(self, report: Document) -> None:
        """Writes a report under its own id, whole or not at all.

        Args:
            report: The report, with its id.

        Raises:
            OSError: It cannot be written.

        Example::

            kept.put(report)
        """

    @abstractmethod
    def read(self, report_id: str) -> Document:
        """A report.

        Args:
            report_id: The report.

        Returns:
            The report.

        Raises:
            ReportError: There is none.

        Example::

            kept.read(report_id)
        """

    @abstractmethod
    def all(self) -> list[Document]:
        """Every report that can be read.

        Returns:
            Newest first.

        Example::

            kept.all()
        """

    @abstractmethod
    def delete(self, report_id: str) -> None:
        """Removes a report.

        Args:
            report_id: The report.

        Raises:
            ReportError: There is none.

        Example::

            kept.delete(report_id)
        """
