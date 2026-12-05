"""The reports, put together."""
from __future__ import annotations

from dishka import Provider, Scope, provide

from wildintel_publisher.entrypoints import config
from wildintel_publisher.modules.reports.application.use_cases import ReportsUseCases
from wildintel_publisher.modules.reports.domain.ports import ReportsService
from wildintel_publisher.modules.reports.infrastructure.report_files import ReportFiles


def build_reports() -> ReportsService:
    """The reports, as files in the folder the settings say.

    Returns:
        The service.
    """
    return ReportsUseCases(ReportFiles(lambda: config.reports_dir()))


class ReportsProvider(Provider):
    """What Dishka gives of the reports."""
    @provide(scope=Scope.APP)
    def service(self) -> ReportsService:
        """The service, one for the whole app.

        Returns:
            ``build_reports()``.
        """
        return build_reports()
