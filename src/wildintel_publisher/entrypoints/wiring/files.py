"""The files module, put together."""
from __future__ import annotations

from dishka import Provider, Scope, provide

from wildintel_publisher.modules.files.application.use_cases import FilesUseCases
from wildintel_publisher.modules.files.domain.ports import FilesService
from wildintel_publisher.modules.files.infrastructure.desktop import LocalDesktop


def build_files() -> FilesService:
    """The files service.

    Returns:
        It.
    """
    return FilesUseCases(LocalDesktop())


class FilesProvider(Provider):
    """What Dishka gives of the files module."""

    @provide(scope=Scope.APP)
    def service(self) -> FilesService:
        """The service, one for the whole app.

        Returns:
            It.
        """
        return build_files()
