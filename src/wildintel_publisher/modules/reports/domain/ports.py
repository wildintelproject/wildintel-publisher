"""The contract of the reports (ReportsService), what it refuses, and its port: where they are kept."""
from __future__ import annotations

import builtins
from abc import ABC, abstractmethod
from collections.abc import Iterable
from pathlib import Path


class ReportError(ValueError):
    """A report that isn't there, or isn't a report's id — reported to the user."""


class BadFormat(ValueError):
    """A format a report can't be had as: it is json or csv."""


class ReportsService(ABC):
    """All that the module of the reports offers."""

    @abstractmethod
    def list(self) -> builtins.list[dict]:
        """What each report says of itself, newest first — without its entries."""

    @abstractmethod
    def read(self, report_id: str) -> dict:
        """A report, whole.

        Raises:
            ReportError: it isn't a report's id, or there is no such report.
        """

    @abstractmethod
    def as_file(self, report_id: str, fmt: str) -> tuple[str, str]:
        """A report to download, as (body, media type): "json" (itself) or "csv" (a row per entry).

        Raises:
            ReportError: there is no such report.
            BadFormat: it is not one of those formats.
        """

    @abstractmethod
    def delete(self, report_id: str) -> None:
        """Removes a report.

        Raises:
            ReportError: there is no such report.
        """

    @abstractmethod
    def delete_older_than(self, days: int) -> int:
        """Removes the reports older than `days` days, and says how many."""

    @abstractmethod
    def save_validation(self, source: Path, product_type: str, *, error: str | None, warnings: Iterable[str] = ()) -> str | None:
        """Keeps the report of validating the product at `source`. Its id, or None if it could not be kept."""

    @abstractmethod
    def save_checks(self, source: Path, product_type: str, structure: builtins.list[dict], deep: builtins.list[dict]) -> str | None:
        """Keeps the report of a dataset's checks, the structural and the deeper ones. Its id, or None if it could not be kept."""

    @abstractmethod
    def save_publication(
        self, title: str, repos: dict[str, dict], *, source_dir: str | None, product_type: str | None, dry_run: bool,
        error: str | None = None,
    ) -> str | None:
        """Keeps the report of one publish run, from its status per repository. Its id, or None if it could not be kept."""


class KeptReports(ABC):
    """Where the reports are kept."""

    @abstractmethod
    def keep(self, report: dict, kind: str, name: str) -> str:
        """Keeps a report under a new id made from its kind and name, never overwriting another. The id, also kept in it.

        Raises:
            OSError: it can't be written.
        """

    @abstractmethod
    def read(self, report_id: str) -> dict:
        """Raises:
            ReportError: there is none.
        """

    @abstractmethod
    def all(self) -> list[dict]:
        """Every report that can be read, newest first."""

    @abstractmethod
    def delete(self, report_id: str) -> None:
        """Raises:
            ReportError: there is none.
        """
