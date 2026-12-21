"""The publication on Hugging Face Hub, put together."""
from __future__ import annotations

import os
from functools import cache
from pathlib import Path
from typing import Any

from dishka import Provider, Scope, provide

from wildintel_publisher.entrypoints.wiring.product_texts import readme_extras
from wildintel_publisher.modules.products.infrastructure.export_build import FileProductExport
from wildintel_publisher.entrypoints.wiring.say import Say, log_say, terminal_say
from wildintel_publisher.entrypoints import config
from wildintel_publisher.modules.repositories.hfh.application.use_cases import HFHUseCases
from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHConfig, HFHService
from wildintel_publisher.modules.repositories.hfh.infrastructure.export_files import DiskExportFiles
from wildintel_publisher.modules.repositories.hfh.infrastructure.hub import HuggingFaceHub
from wildintel_publisher.modules.products.domain.ports import CitationTexts

TOKEN_ENV_VAR = "HF_TOKEN"

_publish_tasks: dict[str, dict[str, Any]] = {}


class SettingsHFHConfig(HFHConfig):
    """The HFH section of settings.toml, read anew each time."""

    def username(self) -> str | None:
        """See ``HFHConfig.username``."""
        return config.load_settings().HFH.username

    def saved_token(self) -> str | None:
        """See ``HFHConfig.saved_token``."""
        return config.load_settings().HFH.token

    def environment_token(self) -> str | None:
        """See ``HFHConfig.environment_token``."""
        return os.environ.get(TOKEN_ENV_VAR)

    def output_dir(self) -> Path:
        """See ``HFHConfig.output_dir``."""
        return config.get_hfh_output_dir()

    def citation_texts(self) -> CitationTexts:
        """See ``HFHConfig.citation_texts``."""
        return config.load_settings().HFH

    def save(self, username: str | None, token: str | None) -> None:
        # The whole Settings is written back, so that no other section is lost.
        """See ``HFHConfig.save``."""
        settings = config.load_settings()
        if username:
            settings.HFH.username = username
        if token:
            settings.HFH.token = token
        config.save_settings(settings)


@cache
def build_hfh(say: Say = terminal_say) -> HFHService:
    """The publication on Hugging Face Hub, built once for each ``say``.

    Args:
        say: Where the progress is said; the terminal by default.

    Returns:
        The service.
    """
    return HFHUseCases(
        SettingsHFHConfig(), HuggingFaceHub(), DiskExportFiles(), FileProductExport(readme_extras), _publish_tasks, say,
    )


class HFHProvider(Provider):
    """What Dishka gives of the publication on Hugging Face Hub."""
    def __init__(self, say: Say = log_say) -> None:
        """Gives services that say what they do somewhere.

        Args:
            say: Where; the log, as the web app has no terminal.
        """
        super().__init__()
        self._say = say

    @provide(scope=Scope.APP)
    def service(self) -> HFHService:
        """The service, one for the whole app.

        Returns:
            ``build_hfh(say)``.
        """
        return build_hfh(self._say)
