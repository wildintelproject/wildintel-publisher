"""The sources, put together."""
from __future__ import annotations

import os
from functools import cache
from typing import Any

from dishka import Provider, Scope, provide

from wildintel_publisher.modules.products.infrastructure.package_files import FilePackageFiles
from wildintel_publisher.entrypoints.wiring.say import Say, log_say, terminal_say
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


# The state of the background fetches, one process wide.
_downloads: dict[str, dict[str, Any]] = {}
_agouti_downloads: dict[str, dict[str, Any]] = {}
_archive_fetches: dict[str, dict[str, Any]] = {}
_clones: dict[str, dict[str, Any]] = {}


def camtrapdp_license() -> License:
    """The licence of the active settings.

    Returns:
        It.
    """
    settings = config.load_settings().CAMTRAPDP
    return License(settings.license_id, settings.license_name, settings.license_url)


class SettingsTrapperConfig(TrapperConfig):
    """The TRAPPER section of settings.toml, shared with the command line and read anew each time."""

    def connection(self) -> tuple[str | None, str | None, str | None]:
        """See ``TrapperConfig.connection``."""
        trapper = config.load_settings().TRAPPER
        return trapper.base_url, trapper.user_name, trapper.user_password

    def save_connection(self, url: str, username: str, password: str) -> None:
        # The whole Settings is written back, so that no other section is lost.
        """See ``TrapperConfig.save_connection``."""
        settings = config.load_settings()
        settings.TRAPPER.base_url, settings.TRAPPER.user_name, settings.TRAPPER.user_password = url, username, password
        config.save_settings(settings)

    def fetch_defaults(self) -> FetchDefaults:
        """See ``TrapperConfig.fetch_defaults``."""
        settings = config.load_settings()
        return FetchDefaults(
            settings.CAMTRAPDP.dataset_name, settings.CAMTRAPDP.description, camtrapdp_license(),
            settings.TRAPPER.retry_attempts, settings.TRAPPER.retry_wait_seconds,
        )


class SettingsAgoutiConfig(AgoutiConfig):
    """The AGOUTI section of settings.toml, read anew each time."""

    def connection(self) -> AgoutiConnection:
        """See ``AgoutiConfig.connection``."""
        agouti = config.load_settings().AGOUTI
        return AgoutiConnection(agouti.base_url, agouti.api_key)

    def environment_key(self) -> str | None:
        """See ``AgoutiConfig.environment_key``."""
        return os.environ.get(AGOUTI_KEY_ENV_VAR)

    def save_connection(self, connection: AgoutiConnection) -> None:
        # The whole Settings is written back, so that no other section is lost.
        """See ``AgoutiConfig.save_connection``."""
        settings = config.load_settings()
        settings.AGOUTI.base_url = connection.base_url
        # A key taken from the environment stays there, not in the file.
        if connection.api_key != self.environment_key():
            settings.AGOUTI.api_key = connection.api_key
        config.save_settings(settings)

    def export_timeout_seconds(self) -> float:
        """See ``AgoutiConfig.export_timeout_seconds``."""
        return config.load_settings().AGOUTI.export_timeout_minutes * 60


@cache
def build_agouti(say: Say = terminal_say) -> AgoutiService:
    """Agouti as a source.

    Args:
        say: Where the progress is said; the terminal by default.

    Returns:
        The service, one per process and ``say``.
    """
    tasks = BackgroundFetches(build_sessions(), _agouti_downloads, product_type="camtrapdp", source_type="agouti")
    return AgoutiUseCases(
        HttpAgoutiGateway(), SettingsAgoutiConfig(), DiskSourceFiles(), _package_files(), tasks, say,
    )


def _package_files():

    """The files of a package.

    Returns:
        Them.
    """
    return FilePackageFiles()


@cache
def build_trapper(say: Say = terminal_say) -> TrapperService:
    """Trapper as a source.

    Args:
        say: Where the progress is said; the terminal by default.

    Returns:
        The service, one per process and ``say``.
    """
    tasks = BackgroundFetches(build_sessions(), _downloads, product_type="camtrapdp", source_type="trapper")
    return TrapperUseCases(SdkTrapperGateway(), SettingsTrapperConfig(), DiskSourceFiles(), _package_files(), tasks, say)


@cache
def build_camtrap_source() -> CamtrapSourceService:
    """A Camtrap DP from a URL or a folder.

    Returns:
        The service, one per process.
    """
    sessions = build_sessions()
    return CamtrapSourceUseCases(
        DiskSourceFiles(), _package_files(), camtrapdp_license, sessions,
        BackgroundFetches(sessions, _archive_fetches, product_type="camtrapdp", source_type="archive"),
        BackgroundFetches(sessions, {}, product_type="camtrapdp", source_type="local"),
    )


@cache
def build_software_source() -> SoftwareSourceService:
    """A git repository as a source.

    Returns:
        The service, one per process.
    """
    tasks = BackgroundFetches(build_sessions(), _clones, product_type="software", source_type="git")
    return SoftwareSourceUseCases(GitCli(), DiskSourceFiles(), tasks)


class SourcesProvider(Provider):
    """Gives the sources to who asks for them."""
    def __init__(self, say: Say = log_say) -> None:
        """Gives services that say what they do somewhere.

        Args:
            say: Where; the log, as the web app has no terminal.
        """
        super().__init__()
        self._say = say

    @provide(scope=Scope.APP)
    def agouti(self) -> AgoutiService:
        """Agouti as a source.

        Returns:
            The service, one for the app.
        """
        return build_agouti(self._say)

    @provide(scope=Scope.APP)
    def trapper(self) -> TrapperService:
        """Trapper as a source.

        Returns:
            The service, one for the app.
        """
        return build_trapper(self._say)

    @provide(scope=Scope.APP)
    def camtrap_source(self) -> CamtrapSourceService:
        """A URL or a folder as a source.

        Returns:
            The service, one for the app.
        """
        return build_camtrap_source()

    @provide(scope=Scope.APP)
    def software_source(self) -> SoftwareSourceService:
        """git as a source.

        Returns:
            The service, one for the app.
        """
        return build_software_source()
