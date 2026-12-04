"""The S3 image hosting, put together."""
from __future__ import annotations

import os
from functools import cache
from typing import Any

from dishka import Provider, Scope, provide

from wildintel_publisher.entrypoints import config
from wildintel_publisher.modules.s3.application.use_cases import S3UseCases
from wildintel_publisher.modules.s3.domain.objects import Remote
from wildintel_publisher.modules.s3.domain.ports import Retries, S3Config, S3Service
from wildintel_publisher.modules.s3.infrastructure.boto_store import BotoStore

ACCESS_KEY_ENV_VAR = "S3_ACCESS_KEY"
SECRET_KEY_ENV_VAR = "S3_SECRET_KEY"

_upload_tasks: dict[str, dict[str, Any]] = {}


class SettingsS3Config(S3Config):
    """The remotes and retries of settings.toml, read anew each time."""

    def remotes(self) -> list[Remote]:
        return [Remote(**remote.model_dump(include=set(Remote.__dataclass_fields__))) for remote in config.load_settings().S3.remotes]

    def retries(self) -> Retries:
        settings = config.load_settings()
        return Retries(settings.S3.retry_attempts, settings.S3.retry_wait_seconds, settings.TRAPPER.download_workers)

    def environment_credentials(self) -> tuple[str | None, str | None]:
        return os.environ.get(ACCESS_KEY_ENV_VAR), os.environ.get(SECRET_KEY_ENV_VAR)


@cache
def build_s3() -> S3Service:
    # Here and not above: the adapters of products still read entrypoints.config, which is what imports this wiring.
    from wildintel_publisher.modules.products.infrastructure.package_media import FilePackageMedia

    return S3UseCases(SettingsS3Config(), BotoStore(), FilePackageMedia(), _upload_tasks)


class S3Provider(Provider):
    @provide(scope=Scope.APP)
    def service(self) -> S3Service:
        return build_s3()
