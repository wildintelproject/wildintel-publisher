"""The sessions, put together."""
from __future__ import annotations

from dishka import Provider, Scope, provide

from wildintel_publisher.modules.sessions.application.use_cases import SessionsUseCases
from wildintel_publisher.modules.sessions.domain.ports import SessionsService
from wildintel_publisher.modules.sessions.infrastructure.session_files import SessionFiles
from wildintel_publisher.modules.settings.infrastructure import config   # until the settings are separated


def build_sessions() -> SessionsService:
    """The sessions, as folders in the folder the settings say."""
    return SessionsUseCases(SessionFiles(lambda: config.get_sessions_dir()))


class SessionsProvider(Provider):
    @provide(scope=Scope.APP)
    def service(self) -> SessionsService:
        return build_sessions()
