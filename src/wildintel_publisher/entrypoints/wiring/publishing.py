"""Publishing to several repositories, put together."""
from __future__ import annotations

import asyncio
from typing import Any

from dishka import Provider, Scope, provide

from wildintel_publisher.entrypoints import config
from wildintel_publisher.entrypoints.wiring.b2share import build_b2share
from wildintel_publisher.entrypoints.wiring.gbif import build_gbif
from wildintel_publisher.entrypoints.wiring.hfh import build_hfh
from wildintel_publisher.entrypoints.wiring.reports import build_reports
from wildintel_publisher.entrypoints.wiring.sessions import build_sessions
from wildintel_publisher.entrypoints.wiring.zenodo import build_zenodo
from wildintel_publisher.modules.publishing.application.previous_version import PreviousVersionLookup
from wildintel_publisher.modules.publishing.application.publish import PublishingUseCases
from wildintel_publisher.modules.publishing.domain.ports import PublishingConfig, PublishingService
from wildintel_publisher.modules.publishing.infrastructure.publication_files import DiskPublicationFiles
from wildintel_publisher.modules.publishing.infrastructure.published import HttpPublishedRepositories

_publish_tasks: dict[str, dict[str, Any]] = {}
_running: set[asyncio.Task] = set()


class SettingsPublishingConfig(PublishingConfig):
    def settings(self) -> Any:
        return config.load_settings()


def build_publishing() -> PublishingService:
    # Here and not above: the adapters of products still read entrypoints.config, which is what imports this wiring.
    from wildintel_publisher.modules.products.infrastructure.export_build import FileProductExport

    settings = SettingsPublishingConfig()
    return PublishingUseCases(
        hfh=build_hfh(), zenodo=build_zenodo(), b2share=build_b2share(), gbif=build_gbif(), sessions=build_sessions(),
        reports=build_reports(), export=FileProductExport(), files=DiskPublicationFiles(), config=settings,
        previous=PreviousVersionLookup(HttpPublishedRepositories(), settings), tasks=_publish_tasks, running=_running,
    )


class PublishingProvider(Provider):
    @provide(scope=Scope.APP)
    def service(self) -> PublishingService:
        return build_publishing()
