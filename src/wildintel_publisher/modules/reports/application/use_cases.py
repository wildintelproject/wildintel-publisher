"""The use cases of the reports: each built from what was done, kept, read, listed, given as a file and removed."""
from __future__ import annotations

import builtins
import json
import logging
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta, timezone
from pathlib import Path

from wildintel_publisher.modules.reports.domain import report as rules
from wildintel_publisher.modules.reports.domain.ports import BadFormat, KeptReports, ReportError, ReportsService

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    """The time now.

    Returns:
        It, in UTC.
    """
    return datetime.now(timezone.utc)


class ReportsUseCases(ReportsService):
    """The contract of the reports over where they are kept.

    A report is a by-product of something else: failing to keep it (a read-only or missing folder...) is logged, never
    raised — it mustn't break the validation or the publication it comes from.
    """

    def __init__(self, kept: KeptReports, now: Callable[[], datetime] = _utc_now) -> None:
        """Builds the use cases.

        Args:
            kept: Where the reports are kept.
            now: The clock.
        """
        self._kept, self._now = kept, now

    def _stamp(self) -> str:
        """The time a report is made.

        Returns:
            It, in ISO 8601, to the second.
        """
        return self._now().isoformat(timespec="seconds")

    def _keep(self, report: dict) -> str | None:
        """Keeps a report, logging instead of raising if it cannot be written.

        Args:
            report: The report.

        Returns:
            Its id, or None.
        """
        try:
            return self._kept.keep(report, report["kind"], rules.report_name(report))
        except OSError as exc:
            logger.warning("Could not keep the %s report: %s", report["kind"], exc)
            return None

    def list(self) -> builtins.list[dict]:
        """See ``ReportsService.list``."""
        return [rules.summary(r) for r in self._kept.all()]

    def read(self, report_id: str) -> dict:
        """See ``ReportsService.read``."""
        if not rules.is_report_id(report_id):
            raise ReportError(f"'{report_id}' isn't a report.")
        return self._kept.read(report_id)

    def as_file(self, report_id: str, fmt: str) -> tuple[str, str]:
        """See ``ReportsService.as_file``."""
        report = self.read(report_id)
        if fmt == "csv":
            return rules.to_csv(report), "text/csv; charset=utf-8"
        if fmt == "json":
            return json.dumps(report, indent=2, ensure_ascii=False), "application/json"
        raise BadFormat("The format is json or csv.")

    def check(self, report: dict) -> None:
        """See ``ReportsService.check``."""
        report_id = report.get("id") if isinstance(report, dict) else None
        if not isinstance(report_id, str) or not rules.is_report_id(report_id):
            raise ReportError(f"'{report_id}' isn't a report.")
        if not isinstance(report.get("kind"), str) or not isinstance(report.get("created_at"), str):
            raise ReportError(f"The report '{report_id}' does not say what it is or when it was made.")

    def put(self, report: dict) -> None:
        """See ``ReportsService.put``."""
        self.check(report)
        self._kept.put(report)

    def delete(self, report_id: str) -> None:
        """See ``ReportsService.delete``."""
        if not rules.is_report_id(report_id):
            raise ReportError(f"'{report_id}' isn't a report.")
        self._kept.delete(report_id)

    def delete_older_than(self, days: int) -> int:
        """See ``ReportsService.delete_older_than``."""
        cutoff = self._now() - timedelta(days=days)
        gone = 0
        for item in self.list():
            try:
                if datetime.fromisoformat(item["created_at"]) < cutoff:
                    self.delete(item["id"])
                    gone += 1
            except (TypeError, ValueError):   # ReportError too
                continue
        return gone

    def save_validation(self, source: Path, product_type: str, *, error: str | None, warnings: Iterable[str] = ()) -> str | None:
        """See ``ReportsService.save_validation``."""
        return self._keep(rules.validation_report(source, product_type, created_at=self._stamp(), error=error, warnings=warnings))

    def save_checks(self, source: Path, product_type: str, structure: builtins.list[dict], deep: builtins.list[dict]) -> str | None:
        """See ``ReportsService.save_checks``."""
        return self._keep(rules.checks_report(source, product_type, structure, deep, created_at=self._stamp()))

    def save_publication(
        self, title: str, repos: dict[str, dict], *, source_dir: str | None, product_type: str | None, dry_run: bool,
        error: str | None = None,
    ) -> str | None:
        """See ``ReportsService.save_publication``."""
        return self._keep(rules.publication_report(
            title, repos, created_at=self._stamp(), source_dir=source_dir, product_type=product_type, dry_run=dry_run, error=error,
        ))
