"""The sources, put together."""
from __future__ import annotations

import os
from functools import cache
from typing import Any

from dishka import Provider, Scope, provide
from dynaconf import loaders
from rich.console import Console

from wildintel_publisher.modules.products.infrastructure.package_files import FilePackageFiles
from wildintel_publisher.entrypoints import config
from wildintel_publisher.entrypoints.wiring.sessions import build_sessions
from wildintel_publisher.modules.sources.application.agouti import AgoutiUseCases
from wildintel_publisher.modules.sources.application.camtrapdp import CamtrapSourceUseCases
from wildintel_publisher.modules.sources.application.software import SoftwareSourceUseCases
from wildintel_publisher.modules.sources.application.tasks import BackgroundFetches
from wildintel_publisher.modules.sources.application.trapper import TrapperUseCases
from wildintel_publisher.modules.sources.domain.ports import (
    AgoutiConfig,
    AgoutiConnection,
    AgoutiService,
    CamtrapSourceService,
    FetchDefaults,
    License,
    SoftwareSourceService,
    TrapperConfig,
    TrapperService,
)
from wildintel_publisher.modules.sources.infrastructure.agouti_api import HttpAgoutiGateway
from wildintel_publisher.modules.sources.infrastructure.git_source import GitCli
from wildintel_publisher.modules.sources.infrastructure.source_files import DiskSourceFiles
from wildintel_publisher.modules.sources.infrastructure.trapper_api import SdkTrapperGateway

AGOUTI_KEY_ENV_VAR = "AGOUTI_API_KEY"

console = Console()

# The state of the background fetches, one process wide.
_downloads: dict[str, dict[str, Any]] = {}
_agouti_downloads: dict[str, dict[str, Any]] = {}
_archive_fetches: dict[str, dict[str, Any]] = {}
_clones: dict[str, dict[str, Any]] = {}


def camtrapdp_license() -> License:
    settings = config.load_settings().CAMTRAPDP
    return License(settings.license_id, settings.license_name, settings.license_url)


class SettingsTrapperConfig(TrapperConfig):
    """The TRAPPER section of settings.toml, shared with the CLI and read anew each time."""

    def connection(self) -> tuple[str | None, str | None, str | None]:
        trapper = config.load_settings().TRAPPER
        return trapper.base_url, trapper.user_name, trapper.user_password

    def save_connection(self, url: str, username: str, password: str) -> None:
        # The whole Settings is written back, so that no other section is lost.
        settings = config.load_settings()
        settings.TRAPPER.base_url, settings.TRAPPER.user_name, settings.TRAPPER.user_password = url, username, password
        loaders.toml_loader.write(str(config.active_config_file()), settings.model_dump(mode="json"), merge=False)

    def fetch_defaults(self) -> FetchDefaults:
        settings = config.load_settings()
        return FetchDefaults(
            settings.CAMTRAPDP.dataset_name, settings.CAMTRAPDP.description, camtrapdp_license(),
            settings.TRAPPER.retry_attempts, settings.TRAPPER.retry_wait_seconds,
        )


class SettingsAgoutiConfig(AgoutiConfig):
    """The AGOUTI section of settings.toml, read anew each time."""

    def connection(self) -> AgoutiConnection:
        agouti = config.load_settings().AGOUTI
        return AgoutiConnection(agouti.base_url, agouti.api_key)

    def environment_key(self) -> str | None:
        return os.environ.get(AGOUTI_KEY_ENV_VAR)

    def save_connection(self, connection: AgoutiConnection) -> None:
        # The whole Settings is written back, so that no other section is lost.
        settings = config.load_settings()
        settings.AGOUTI.base_url = connection.base_url
        # A key taken from the environment stays there, not in the file.
        if connection.api_key != self.environment_key():
            settings.AGOUTI.api_key = connection.api_key
        loaders.toml_loader.write(str(config.active_config_file()), settings.model_dump(mode="json"), merge=False)

    def export_timeout_seconds(self) -> float:
        return config.load_settings().AGOUTI.export_timeout_minutes * 60


@cache
def build_agouti() -> AgoutiService:
    tasks = BackgroundFetches(build_sessions(), _agouti_downloads, product_type="camtrapdp", source_type="agouti")
    return AgoutiUseCases(
        HttpAgoutiGateway(), SettingsAgoutiConfig(), DiskSourceFiles(), _package_files(), tasks, console.print,
    )


def _package_files():

    return FilePackageFiles()


@cache
def build_trapper() -> TrapperService:
    tasks = BackgroundFetches(build_sessions(), _downloads, product_type="camtrapdp", source_type="trapper")
    return TrapperUseCases(SdkTrapperGateway(), SettingsTrapperConfig(), DiskSourceFiles(), _package_files(), tasks, console.print)


@cache
def build_camtrap_source() -> CamtrapSourceService:
    sessions = build_sessions()
    return CamtrapSourceUseCases(
        DiskSourceFiles(), _package_files(), camtrapdp_license, sessions,
        BackgroundFetches(sessions, _archive_fetches, product_type="camtrapdp", source_type="archive"),
        BackgroundFetches(sessions, {}, product_type="camtrapdp", source_type="local"),
    )


@cache
def build_software_source() -> SoftwareSourceService:
    tasks = BackgroundFetches(build_sessions(), _clones, product_type="software", source_type="git")
    return SoftwareSourceUseCases(GitCli(), DiskSourceFiles(), tasks)


class SourcesProvider(Provider):
    @provide(scope=Scope.APP)
    def agouti(self) -> AgoutiService:
        return build_agouti()

    @provide(scope=Scope.APP)
    def trapper(self) -> TrapperService:
        return build_trapper()

    @provide(scope=Scope.APP)
    def camtrap_source(self) -> CamtrapSourceService:
        return build_camtrap_source()

    @provide(scope=Scope.APP)
    def software_source(self) -> SoftwareSourceService:
        return build_software_source()
