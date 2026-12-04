"""The reports, put together."""
from __future__ import annotations

from dishka import Provider, Scope, provide

from wildintel_publisher.modules.settings.infrastructure import config   # until the settings are a module of their own
from wildintel_publisher.modules.reports.application.use_cases import ReportsUseCases
from wildintel_publisher.modules.reports.domain.ports import ReportsService
from wildintel_publisher.modules.reports.infrastructure.report_files import ReportFiles


def build_reports() -> ReportsService:
    """The reports, as files in the folder the settings say."""
    return ReportsUseCases(ReportFiles(lambda: config.reports_dir()))


class ReportsProvider(Provider):
    @provide(scope=Scope.APP)
    def service(self) -> ReportsService:
        return build_reports()
