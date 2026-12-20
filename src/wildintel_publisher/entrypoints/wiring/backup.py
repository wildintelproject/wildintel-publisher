"""The backups, put together."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from dishka import Provider, Scope, provide

from wildintel_publisher.entrypoints.wiring.publications import build_publications
from wildintel_publisher.entrypoints.wiring.reports import build_reports
from wildintel_publisher.entrypoints.wiring.settings import build_settings
from wildintel_publisher.modules.backup.application.use_cases import BackupUseCases
from wildintel_publisher.modules.backup.domain.ports import BackupService
from wildintel_publisher.modules.backup.infrastructure.outside import KeptConfigs, KeptPublications, KeptReportsOfABackup
from wildintel_publisher.modules.backup.infrastructure.zip_files import ZipArchives
from wildintel_publisher.entrypoints.wiring.updates import build_updates


def build_backup() -> BackupService:
    """The backups of what this computer keeps.

    Returns:
        The service.
    """
    return BackupUseCases(
        ZipArchives(),
        {
            "configs": KeptConfigs(build_settings()),
            "publications": KeptPublications(build_publications()),
            "reports": KeptReportsOfABackup(build_reports()),
        },
        app_version=build_updates().current_version, now=lambda: datetime.now(timezone.utc),
        folder_exists=lambda path: bool(path) and Path(path).is_dir(),
    )


class BackupProvider(Provider):
    """What Dishka gives of the backups."""
    @provide(scope=Scope.APP)
    def service(self) -> BackupService:
        """The service, one for the whole app.

        Returns:
            ``build_backup()``.
        """
        return build_backup()
