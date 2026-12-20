"""The updates module, put together."""
from __future__ import annotations

from dishka import Provider, Scope, provide

from wildintel_publisher.modules.updates.application.use_cases import UpdatesUseCases
from wildintel_publisher.modules.updates.domain.ports import UpdatesService
from wildintel_publisher.modules.updates.infrastructure.github import GitHubReleases


def build_updates() -> UpdatesService:
    """The updates service.

    Returns:
        It.
    """
    return UpdatesUseCases(GitHubReleases())


class UpdatesProvider(Provider):
    """What Dishka gives of the updates module."""

    @provide(scope=Scope.APP)
    def service(self) -> UpdatesService:
        """The service, one for the whole app.

        Returns:
            It.
        """
        return build_updates()
