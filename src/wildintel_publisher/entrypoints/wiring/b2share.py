"""The publication on B2SHARE, put together."""
from __future__ import annotations

import os
from functools import cache
from pathlib import Path
from typing import Any

from dishka import Provider, Scope, provide
from dynaconf import loaders
from rich.console import Console

from wildintel_publisher.entrypoints import config
from wildintel_publisher.entrypoints.wiring.hfh import build_hfh
from wildintel_publisher.modules.b2share.application.use_cases import B2ShareUseCases
from wildintel_publisher.modules.b2share.domain.ports import RecordLimits, B2ShareConfig, B2ShareService
from wildintel_publisher.modules.b2share.infrastructure.b2share_api import HttpB2ShareApi

TOKEN_ENV_VAR = "B2SHARE_TOKEN"

console = Console()
_publish_tasks: dict[str, dict[str, Any]] = {}


class SettingsB2ShareConfig(B2ShareConfig):
    """The B2SHARE section of settings.toml, read anew each time."""

    def environment(self) -> str:
        return config.load_settings().B2SHARE.environment

    def value(self, field: str, environment: str | None = None) -> str | None:
        return config.load_settings().B2SHARE.value_for(field, environment)

    def environment_token(self) -> str | None:
        return os.environ.get(TOKEN_ENV_VAR)

    def output_dir(self) -> Path:
        return config.get_b2share_output_dir()

    def limits(self) -> RecordLimits:
        return config.load_settings().B2SHARE

    def save(self, environment: str | None, community_id: str | None, token: str | None) -> None:
        # The whole Settings is written back, so that no other section is lost.
        settings = config.load_settings()
        if environment:
            settings.B2SHARE.environment = environment
        if community_id:
            setattr(settings.B2SHARE, f"{settings.B2SHARE.environment}_community_id", community_id)
        if token:
            setattr(settings.B2SHARE, f"{settings.B2SHARE.environment}_token", token)
        loaders.toml_loader.write(str(config.active_config_file()), settings.model_dump(mode="json"), merge=False)


@cache
def build_b2share() -> B2ShareService:
    # Here and not above: the adapters of products still read entrypoints.config, which is what imports this wiring.
    from wildintel_publisher.modules.products.infrastructure.export_build import FileProductExport
    from wildintel_publisher.modules.products.infrastructure.record_files import DiskRecordFiles

    return B2ShareUseCases(
        SettingsB2ShareConfig(), HttpB2ShareApi(), DiskRecordFiles(), FileProductExport(), build_hfh(), _publish_tasks,
        console.print,
    )


class B2ShareProvider(Provider):
    @provide(scope=Scope.APP)
    def service(self) -> B2ShareService:
        return build_b2share()
