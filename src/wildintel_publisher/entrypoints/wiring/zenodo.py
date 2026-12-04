"""The publication on Zenodo, put together."""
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
from wildintel_publisher.modules.zenodo.application.use_cases import ZenodoUseCases
from wildintel_publisher.modules.zenodo.domain.ports import RecordLimits, ZenodoConfig, ZenodoService
from wildintel_publisher.modules.zenodo.infrastructure.zenodo_api import HttpZenodoApi

TOKEN_ENV_VAR = "ZENODO_TOKEN"

console = Console()
_publish_tasks: dict[str, dict[str, Any]] = {}


class SettingsZenodoConfig(ZenodoConfig):
    """The ZENODO section of settings.toml, read anew each time."""

    def environment(self) -> str:
        return config.load_settings().ZENODO.environment

    def value(self, field: str, environment: str | None = None) -> str | None:
        return config.load_settings().ZENODO.value_for(field, environment)

    def environment_token(self) -> str | None:
        return os.environ.get(TOKEN_ENV_VAR)

    def output_dir(self) -> Path:
        return config.get_zenodo_output_dir()

    def limits(self) -> RecordLimits:
        return config.load_settings().ZENODO

    def save(self, environment: str | None, communities: str | None, token: str | None) -> None:
        # The whole Settings is written back, so that no other section is lost.
        settings = config.load_settings()
        if environment:
            settings.ZENODO.environment = environment
        if communities:
            setattr(settings.ZENODO, f"{settings.ZENODO.environment}_communities", communities)
        if token:
            setattr(settings.ZENODO, f"{settings.ZENODO.environment}_token", token)
        loaders.toml_loader.write(str(config.active_config_file()), settings.model_dump(mode="json"), merge=False)


@cache
def build_zenodo() -> ZenodoService:
    # Here and not above: the adapters of products still read entrypoints.config, which is what imports this wiring.
    from wildintel_publisher.modules.products.infrastructure.export_build import FileProductExport
    from wildintel_publisher.modules.products.infrastructure.record_files import DiskRecordFiles

    return ZenodoUseCases(
        SettingsZenodoConfig(), HttpZenodoApi(), DiskRecordFiles(), FileProductExport(), build_hfh(), _publish_tasks,
        console.print,
    )


class ZenodoProvider(Provider):
    @provide(scope=Scope.APP)
    def service(self) -> ZenodoService:
        return build_zenodo()
