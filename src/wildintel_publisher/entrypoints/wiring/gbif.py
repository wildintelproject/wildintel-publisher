"""The GBIF registration, put together."""
from __future__ import annotations

import os
from pathlib import Path

from dishka import Provider, Scope, provide

from wildintel_publisher.modules.products.infrastructure.export_files import FileExportCitation, ZipCamtrapArchive
from wildintel_publisher.entrypoints.wiring.say import Say, log_say, terminal_say
from wildintel_publisher.entrypoints import config
from wildintel_publisher.modules.repositories.gbif.application.use_cases import GBIFUseCases
from wildintel_publisher.modules.repositories.gbif.domain.ports import GBIFConfig, GBIFService
from wildintel_publisher.modules.repositories.gbif.infrastructure.files import DownloadedArchive, HuggingFaceFiles, JsonRecords
from wildintel_publisher.modules.repositories.gbif.infrastructure.registry_api import HttpGBIFRegistry
from wildintel_publisher.shared.environment import Environment

USERNAME_ENV_VAR = "GBIF_USERNAME"
PASSWORD_ENV_VAR = "GBIF_PASSWORD"



class SettingsGBIFConfig(GBIFConfig):
    """The GBIF section of settings.toml, read anew each time."""

    def environment(self) -> Environment:
        """See ``GBIFConfig.environment``."""
        return config.load_settings().GBIF.environment or "sandbox"

    def registry_language(self) -> str:
        """See ``GBIFConfig.registry_language``."""
        return config.load_settings().GBIF.registry_language or "eng"

    def output_dir(self) -> Path:
        """See ``GBIFConfig.output_dir``."""
        return config.get_gbif_output_dir()

    def value(self, field: str, environment: str | None = None) -> str | None:
        """See ``GBIFConfig.value``."""
        return config.load_settings().GBIF.value_for(field, environment)

    def environment_credentials(self) -> tuple[str | None, str | None]:
        """See ``GBIFConfig.environment_credentials``."""
        return os.environ.get(USERNAME_ENV_VAR), os.environ.get(PASSWORD_ENV_VAR)

    def installations(self) -> list[dict]:
        """See ``GBIFConfig.installations``."""
        return [installation.model_dump() for installation in config.load_settings().GBIF.installations]

    def save(
        self, environment: Environment | None, publishing_organization_key: str | None, installation_key: str | None,
        registry_language: str | None, username: str | None, password: str | None,
    ) -> None:
        # The whole Settings is written back, so that no other section is lost.
        """See ``GBIFConfig.save``."""
        settings = config.load_settings()
        if environment:
            settings.GBIF.environment = environment
        prefix = settings.GBIF.environment
        for name, value in (("publishing_organization_key", publishing_organization_key),
                            ("installation_key", installation_key), ("username", username), ("password", password)):
            if value:
                setattr(settings.GBIF, f"{prefix}_{name}", value)
        if registry_language:
            settings.GBIF.registry_language = registry_language
        config.save_settings(settings)


def build_gbif(say: Say = terminal_say) -> GBIFService:
    """The GBIF registration, put together.

    Args:
        say: Where the progress is said; the terminal by default.

    Returns:
        The service.
    """
    return GBIFUseCases(
        SettingsGBIFConfig(), HttpGBIFRegistry(), JsonRecords(), DownloadedArchive(ZipCamtrapArchive()),
        FileExportCitation(), HuggingFaceFiles(), say,
    )


class GBIFProvider(Provider):
    """What Dishka gives of the GBIF registration."""
    def __init__(self, say: Say = log_say) -> None:
        """Gives services that say what they do somewhere.

        Args:
            say: Where; the log, as the web app has no terminal.
        """
        super().__init__()
        self._say = say

    @provide(scope=Scope.APP)
    def service(self) -> GBIFService:
        """The service, one for the whole app.

        Returns:
            ``build_gbif(say)``.
        """
        return build_gbif(self._say)
