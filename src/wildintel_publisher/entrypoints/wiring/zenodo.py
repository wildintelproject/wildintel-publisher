"""The publication on Zenodo, put together."""
from __future__ import annotations

import os
from functools import cache
from pathlib import Path
from typing import Any

from dishka import Provider, Scope, provide

from wildintel_publisher.entrypoints.wiring.product_texts import readme_extras
from wildintel_publisher.modules.products.infrastructure.export_build import FileProductExport
from wildintel_publisher.modules.products.infrastructure.record_files import DiskRecordFiles
from wildintel_publisher.entrypoints.wiring.say import Say, log_say, terminal_say
from wildintel_publisher.entrypoints import config
from wildintel_publisher.entrypoints.wiring.hfh import build_hfh
from wildintel_publisher.modules.repositories.zenodo.application.use_cases import ZenodoUseCases
from wildintel_publisher.modules.repositories.zenodo.domain.ports import RecordLimits, ZenodoConfig, ZenodoService
from wildintel_publisher.modules.repositories.zenodo.infrastructure.zenodo_api import HttpZenodoApi
from wildintel_publisher.shared.environment import Environment

TOKEN_ENV_VAR = "ZENODO_TOKEN"

_publish_tasks: dict[str, dict[str, Any]] = {}


class SettingsZenodoConfig(ZenodoConfig):
    """The ZENODO section of settings.toml, read anew each time."""

    def environment(self) -> Environment:
        """See ``ZenodoConfig.environment``."""
        return config.load_settings().ZENODO.environment or "sandbox"

    def value(self, field: str, environment: str | None = None) -> str | None:
        """See ``ZenodoConfig.value``."""
        return config.load_settings().ZENODO.value_for(field, environment)

    def environment_token(self) -> str | None:
        """See ``ZenodoConfig.environment_token``."""
        return os.environ.get(TOKEN_ENV_VAR)

    def output_dir(self) -> Path:
        """See ``ZenodoConfig.output_dir``."""
        return config.get_zenodo_output_dir()

    def limits(self) -> RecordLimits:
        """See ``ZenodoConfig.limits``."""
        return config.load_settings().ZENODO

    def save(self, environment: Environment | None, communities: str | None, token: str | None) -> None:
        # The whole Settings is written back, so that no other section is lost.
        """See ``ZenodoConfig.save``."""
        settings = config.load_settings()
        if environment:
            settings.ZENODO.environment = environment
        if communities:
            setattr(settings.ZENODO, f"{settings.ZENODO.environment}_communities", communities)
        if token:
            setattr(settings.ZENODO, f"{settings.ZENODO.environment}_token", token)
        config.save_settings(settings)


@cache
def build_zenodo(say: Say = terminal_say) -> ZenodoService:
    """The publication on Zenodo, built once for each ``say``.

    Args:
        say: Where the progress is said; the terminal by default.

    Returns:
        The service.
    """
    return ZenodoUseCases(
        SettingsZenodoConfig(), HttpZenodoApi(), DiskRecordFiles(), FileProductExport(readme_extras), build_hfh(say), _publish_tasks,
        say,
    )


class ZenodoProvider(Provider):
    """What Dishka gives of the publication on Zenodo."""
    def __init__(self, say: Say = log_say) -> None:
        """Gives services that say what they do somewhere.

        Args:
            say: Where; the log, as the web app has no terminal.
        """
        super().__init__()
        self._say = say

    @provide(scope=Scope.APP)
    def service(self) -> ZenodoService:
        """The service, one for the whole app.

        Returns:
            ``build_zenodo(say)``.
        """
        return build_zenodo(self._say)
