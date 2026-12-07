"""The record of publications, put together."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from dishka import Provider, Scope, provide

from wildintel_publisher.entrypoints import config
from wildintel_publisher.entrypoints.wiring.products import build_product_metadata, build_yolo
from wildintel_publisher.entrypoints.wiring.sessions import build_sessions
from wildintel_publisher.modules.publications.application.use_cases import PublicationsUseCases
from wildintel_publisher.modules.publications.domain.ports import PublicationsService
from wildintel_publisher.modules.publications.infrastructure.product_facts import DiskProductFacts
from wildintel_publisher.modules.publications.infrastructure.record_files import RecordFiles


def publications_dir() -> Path:
    """Where the records are kept: beside the settings file, whichever configuration is in use.

    Returns:
        The folder.
    """
    return config.DEFAULT_CONFIG_FILE.parent / "publications"


def build_publications() -> PublicationsService:
    """The record of publications.

    Returns:
        The service.
    """
    return PublicationsUseCases(
        RecordFiles(lambda: publications_dir()), build_sessions(), DiskProductFacts(build_product_metadata(), build_yolo()),
        lambda: datetime.now(timezone.utc).isoformat(),
    )


class PublicationsProvider(Provider):
    """What Dishka gives of the records."""
    @provide(scope=Scope.APP)
    def service(self) -> PublicationsService:
        """The service, one for the whole app.

        Returns:
            ``build_publications()``.
        """
        return build_publications()
