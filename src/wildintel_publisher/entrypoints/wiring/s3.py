"""The S3 image hosting, put together."""
from __future__ import annotations

import os
from functools import cache
from typing import Any

from dishka import Provider, Scope, provide

from wildintel_publisher.modules.products.infrastructure.package_media import FilePackageMedia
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
        """See ``S3Config.remotes``."""
        return [Remote(**remote.model_dump(include=set(Remote.__dataclass_fields__))) for remote in config.load_settings().S3.remotes]

    def retries(self) -> Retries:
        """See ``S3Config.retries``. The download workers are those of the TRAPPER settings."""
        settings = config.load_settings()
        return Retries(settings.S3.retry_attempts, settings.S3.retry_wait_seconds, settings.TRAPPER.download_workers)

    def environment_credentials(self) -> tuple[str | None, str | None]:
        """See ``S3Config.environment_credentials``."""
        return os.environ.get(ACCESS_KEY_ENV_VAR), os.environ.get(SECRET_KEY_ENV_VAR)


@cache
def build_s3() -> S3Service:
    """The S3 image hosting, built once.

    Returns:
        The service.
    """
    return S3UseCases(SettingsS3Config(), BotoStore(), FilePackageMedia(), _upload_tasks)


class S3Provider(Provider):
    """What Dishka gives of the S3 image hosting."""
    @provide(scope=Scope.APP)
    def service(self) -> S3Service:
        """The service, one for the whole app.

        Returns:
            ``build_s3()``.
        """
        return build_s3()
