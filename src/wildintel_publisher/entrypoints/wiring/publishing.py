"""Publishing to several repositories, put together."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from dishka import Provider, Scope, provide

from wildintel_publisher.entrypoints.wiring.product_texts import readme_extras
from wildintel_publisher.modules.products.infrastructure.export_build import FileProductExport
from wildintel_publisher.entrypoints import config
from wildintel_publisher.entrypoints.wiring.b2share import build_b2share
from wildintel_publisher.entrypoints.wiring.gbif import build_gbif
from wildintel_publisher.entrypoints.wiring.hfh import build_hfh
from wildintel_publisher.entrypoints.wiring.publications import build_publications
from wildintel_publisher.entrypoints.wiring.reports import build_reports
from wildintel_publisher.entrypoints.wiring.say import Say, log_say, terminal_say
from wildintel_publisher.entrypoints.wiring.sessions import build_sessions
from wildintel_publisher.entrypoints.wiring.zenodo import build_zenodo
from wildintel_publisher.modules.publishing.application.previous_version import PreviousVersionLookup
from wildintel_publisher.modules.publishing.application.publish import PublishingUseCases
from wildintel_publisher.modules.publishing.domain.ports import PublishingConfig, PublishingService, RunSettings
from wildintel_publisher.modules.publishing.infrastructure.publication_files import DiskPublicationFiles
from wildintel_publisher.modules.publishing.infrastructure.published import HttpPublishedRepositories
from wildintel_publisher.shared.environment import Environment

_publish_tasks: dict[str, dict[str, Any]] = {}
_running: set[threading.Thread] = set()


class SettingsPublishingConfig(PublishingConfig):
    """``PublishingConfig`` over the settings and the app's folders."""

    def output_dir(self, repo: str) -> Path:
        """See ``PublishingConfig.output_dir``: the repository's folder in the app's documents folder."""
        return {
            "hfh": config.get_hfh_output_dir, "zenodo": config.get_zenodo_output_dir,
            "b2share": config.get_b2share_output_dir, "gbif": config.get_gbif_output_dir,
        }[repo]()

    def run_settings(self) -> RunSettings:
        """See ``PublishingConfig.run_settings``."""
        settings = config.load_settings()
        return RunSettings(hfh=settings.HFH, zenodo=settings.ZENODO, b2share=settings.B2SHARE)

    def hub_token(self) -> str | None:
        """See ``PublishingConfig.hub_token``."""
        return config.load_settings().HFH.token

    def default_environment(self, repo: str) -> Environment | None:
        """See ``PublishingConfig.default_environment``."""
        settings = config.load_settings()
        return {"zenodo": settings.ZENODO.environment, "b2share": settings.B2SHARE.environment, "gbif": settings.GBIF.environment}[repo]


def build_publishing(say: Say = terminal_say) -> PublishingService:
    """Publishing, over every repository.

    Args:
        say: Where the repositories say their progress; the terminal by default.

    Returns:
        The service; the state of the runs is shared by all of them.
    """
    settings = SettingsPublishingConfig()
    return PublishingUseCases(
        hfh=build_hfh(say), zenodo=build_zenodo(say), b2share=build_b2share(say), gbif=build_gbif(say), sessions=build_sessions(),
        reports=build_reports(), publications=build_publications(), export=FileProductExport(readme_extras), files=DiskPublicationFiles(), config=settings,
        previous=PreviousVersionLookup(HttpPublishedRepositories(), settings), tasks=_publish_tasks, running=_running,
    )


class PublishingProvider(Provider):
    """Gives publishing to who asks for it."""
    def __init__(self, say: Say = log_say) -> None:
        """Gives services that say what they do somewhere.

        Args:
            say: Where; the log, as the web app has no terminal.
        """
        super().__init__()
        self._say = say

    @provide(scope=Scope.APP)
    def service(self) -> PublishingService:
        """Publishing.

        Returns:
            The service, one for the app.
        """
        return build_publishing(self._say)
