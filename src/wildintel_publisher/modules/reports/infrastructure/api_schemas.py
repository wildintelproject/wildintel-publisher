"""The answers of the routes of the reports. What a report kept by another version lacks is left out."""
from wildintel_publisher.shared.answers import Answer, ExactAnswer


class ReportTotals(Answer):
    entries: int
    ok: int
    failed: int
    warnings: int


class ReportSummaryAnswer(Answer):
    id: str | None = None
    kind: str | None = None
    title: str | None = None
    created_at: str | None = None
    source_dir: str | None = None
    product_type: str | None = None
    checked: int | None = None
    totals: ReportTotals | None = None


class ReportCheckCounts(Answer):
    label: str
    ok: int
    failed: int
    warnings: int


class ReportEntry(Answer):
    identifier: str
    check: str
    status: str
    message: str


class ReportAnswer(ReportSummaryAnswer):
    parameters: dict | None = None
    checks: dict[str, ReportCheckCounts] | None = None
    entries: list[ReportEntry] | None = None


class DeletedReportAnswer(ExactAnswer):
    status: str
