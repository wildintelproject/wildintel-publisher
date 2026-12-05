"""The sessions, put together."""
from __future__ import annotations

from dishka import Provider, Scope, provide

from wildintel_publisher.modules.sessions.application.use_cases import SessionsUseCases
from wildintel_publisher.modules.sessions.domain.ports import SessionsService
from wildintel_publisher.modules.sessions.infrastructure.session_files import SessionFiles
from wildintel_publisher.entrypoints import config


def build_sessions() -> SessionsService:
    """The sessions, as folders in the folder the settings say.

    Returns:
        The service.
    """
    return SessionsUseCases(SessionFiles(lambda: config.get_sessions_dir()))


class SessionsProvider(Provider):
    """What Dishka gives of the sessions."""
    @provide(scope=Scope.APP)
    def service(self) -> SessionsService:
        """The service, one for the whole app.

        Returns:
            ``build_sessions()``.
        """
        return build_sessions()
