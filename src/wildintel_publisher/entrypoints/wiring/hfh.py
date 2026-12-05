"""The publication on Hugging Face Hub, put together."""
from __future__ import annotations

import os
from functools import cache
from pathlib import Path
from typing import Any

from dishka import Provider, Scope, provide
from dynaconf import loaders
from rich.console import Console

from wildintel_publisher.modules.products.infrastructure.export_build import FileProductExport
from wildintel_publisher.entrypoints import config
from wildintel_publisher.modules.repositories.hfh.application.use_cases import HFHUseCases
from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHConfig, HFHService
from wildintel_publisher.modules.repositories.hfh.infrastructure.export_files import DiskExportFiles
from wildintel_publisher.modules.repositories.hfh.infrastructure.hub import HuggingFaceHub
from wildintel_publisher.modules.products.domain.ports import CitationTexts

TOKEN_ENV_VAR = "HF_TOKEN"

console = Console()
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
        loaders.toml_loader.write(str(config.active_config_file()), settings.model_dump(mode="json"), merge=False)


@cache
def build_hfh() -> HFHService:
    """The publication on Hugging Face Hub, built once.

    Returns:
        The service.
    """
    return HFHUseCases(
        SettingsHFHConfig(), HuggingFaceHub(), DiskExportFiles(), FileProductExport(), _publish_tasks, console.print,
    )


class HFHProvider(Provider):
    """What Dishka gives of the publication on Hugging Face Hub."""
    @provide(scope=Scope.APP)
    def service(self) -> HFHService:
        """The service, one for the whole app.

        Returns:
            ``build_hfh()``.
        """
        return build_hfh()
