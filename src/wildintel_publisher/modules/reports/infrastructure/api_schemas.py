"""The answers of the routes of the reports. What a report kept by another version lacks is left out."""
from wildintel_publisher.shared.answers import Answer, ExactAnswer


class ReportTotals(Answer):
    """How many entries a report has, by status."""
    entries: int
    ok: int
    failed: int
    warnings: int


class ReportSummaryAnswer(Answer):
    """What a report says of itself."""
    id: str | None = None
    kind: str | None = None
    title: str | None = None
    created_at: str | None = None
    source_dir: str | None = None
    product_type: str | None = None
    checked: int | None = None
    totals: ReportTotals | None = None


class ReportCheckCounts(Answer):
    """How many entries of one check there are, by status."""
    label: str
    ok: int
    failed: int
    warnings: int


class ReportEntry(Answer):
    """One check of one thing."""
    identifier: str
    check: str
    status: str
    message: str


class ReportAnswer(ReportSummaryAnswer):
    """A report, whole."""
    parameters: dict | None = None
    checks: dict[str, ReportCheckCounts] | None = None
    entries: list[ReportEntry] | None = None


class DeletedReportAnswer(ExactAnswer):
    """The answer to removing a report."""
    status: str
