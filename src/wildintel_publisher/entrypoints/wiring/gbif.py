"""The GBIF registration, put together."""
from __future__ import annotations

import os
from pathlib import Path

from dishka import Provider, Scope, provide
from dynaconf import loaders
from rich.console import Console

from wildintel_publisher.entrypoints import config
from wildintel_publisher.modules.gbif.application.use_cases import GBIFUseCases
from wildintel_publisher.modules.gbif.domain.ports import GBIFConfig, GBIFService
from wildintel_publisher.modules.gbif.infrastructure.files import DownloadedArchive, HuggingFaceFiles, JsonRecords
from wildintel_publisher.modules.gbif.infrastructure.registry_api import HttpGBIFRegistry

USERNAME_ENV_VAR = "GBIF_USERNAME"
PASSWORD_ENV_VAR = "GBIF_PASSWORD"

console = Console()


class SettingsGBIFConfig(GBIFConfig):
    """The GBIF section of settings.toml, read anew each time."""

    def environment(self) -> str:
        return config.load_settings().GBIF.environment

    def registry_language(self) -> str:
        return config.load_settings().GBIF.registry_language

    def output_dir(self) -> Path:
        return config.get_gbif_output_dir()

    def value(self, field: str, environment: str | None = None) -> str | None:
        return config.load_settings().GBIF.value_for(field, environment)

    def environment_credentials(self) -> tuple[str | None, str | None]:
        return os.environ.get(USERNAME_ENV_VAR), os.environ.get(PASSWORD_ENV_VAR)

    def installations(self) -> list[dict]:
        return [installation.model_dump() for installation in config.load_settings().GBIF.installations]

    def save(
        self, environment: str | None, publishing_organization_key: str | None, installation_key: str | None,
        registry_language: str | None, username: str | None, password: str | None,
    ) -> None:
        # The whole Settings is written back, so that no other section is lost.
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
        loaders.toml_loader.write(str(config.active_config_file()), settings.model_dump(mode="json"), merge=False)


def build_gbif() -> GBIFService:
    # Here and not above: the adapters of products still read entrypoints.config, which is what imports this wiring.
    from wildintel_publisher.modules.products.infrastructure.export_files import FileExportCitation, ZipCamtrapArchive

    return GBIFUseCases(
        SettingsGBIFConfig(), HttpGBIFRegistry(), JsonRecords(), DownloadedArchive(ZipCamtrapArchive()),
        FileExportCitation(), HuggingFaceFiles(), console.print,
    )


class GBIFProvider(Provider):
    @provide(scope=Scope.APP)
    def service(self) -> GBIFService:
        return build_gbif()
