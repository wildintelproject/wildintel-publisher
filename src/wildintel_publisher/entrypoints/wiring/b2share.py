"""The publication on B2SHARE, put together."""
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
from wildintel_publisher.modules.repositories.b2share.application.use_cases import B2ShareUseCases
from wildintel_publisher.modules.repositories.b2share.domain.ports import RecordLimits, B2ShareConfig, B2ShareService
from wildintel_publisher.modules.repositories.b2share.infrastructure.b2share_api import HttpB2ShareApi
from wildintel_publisher.shared.environment import Environment

TOKEN_ENV_VAR = "B2SHARE_TOKEN"

_publish_tasks: dict[str, dict[str, Any]] = {}


class SettingsB2ShareConfig(B2ShareConfig):
    """The B2SHARE section of settings.toml, read anew each time."""

    def environment(self) -> Environment:
        """See ``B2ShareConfig.environment``."""
        return config.load_settings().B2SHARE.environment or "sandbox"

    def value(self, field: str, environment: str | None = None) -> str | None:
        """See ``B2ShareConfig.value``."""
        return config.load_settings().B2SHARE.value_for(field, environment)

    def environment_token(self) -> str | None:
        """See ``B2ShareConfig.environment_token``."""
        return os.environ.get(TOKEN_ENV_VAR)

    def output_dir(self) -> Path:
        """See ``B2ShareConfig.output_dir``."""
        return config.get_b2share_output_dir()

    def limits(self) -> RecordLimits:
        """See ``B2ShareConfig.limits``."""
        return config.load_settings().B2SHARE

    def save(self, environment: Environment | None, community_id: str | None, token: str | None) -> None:
        # The whole Settings is written back, so that no other section is lost.
        """See ``B2ShareConfig.save``."""
        settings = config.load_settings()
        if environment:
            settings.B2SHARE.environment = environment
        if community_id:
            setattr(settings.B2SHARE, f"{settings.B2SHARE.environment}_community_id", community_id)
        if token:
            setattr(settings.B2SHARE, f"{settings.B2SHARE.environment}_token", token)
        config.save_settings(settings)


@cache
def build_b2share(say: Say = terminal_say) -> B2ShareService:
    """The publication on B2SHARE, built once for each ``say``.

    Args:
        say: Where the progress is said; the terminal by default.

    Returns:
        The service.
    """
    return B2ShareUseCases(
        SettingsB2ShareConfig(), HttpB2ShareApi(), DiskRecordFiles(), FileProductExport(readme_extras), build_hfh(say), _publish_tasks,
        say,
    )


class B2ShareProvider(Provider):
    """What Dishka gives of the publication on B2SHARE."""
    def __init__(self, say: Say = log_say) -> None:
        """Gives services that say what they do somewhere.

        Args:
            say: Where; the log, as the web app has no terminal.
        """
        super().__init__()
        self._say = say

    @provide(scope=Scope.APP)
    def service(self) -> B2ShareService:
        """The service, one for the whole app.

        Returns:
            ``build_b2share(say)``.
        """
        return build_b2share(self._say)
