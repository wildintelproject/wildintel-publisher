"""The settings, put together."""
from __future__ import annotations

from dishka import Provider, Scope, provide

from wildintel_publisher.modules.settings.application.use_cases import SettingsUseCases
from wildintel_publisher.modules.settings.domain.ports import SettingsService
from wildintel_publisher.modules.settings.infrastructure.toml_files import TomlSettingsFiles
from wildintel_publisher.shared import folders, logging_setup
from wildintel_publisher.modules.settings.infrastructure.app_log import FileAppLog


def build_settings() -> SettingsService:
    """The settings, as TOML files in the app's folder of the user.

    Returns:
        The service.
    """
    return SettingsUseCases(
        TomlSettingsFiles(lambda: folders.DEFAULT_CONFIG_FILE, lambda: folders.CONFIGS_DIR, lambda: folders.ACTIVE_CONFIG_POINTER),
        default_reports_dir=lambda: folders.default_reports_dir(), default_sessions_dir=lambda: folders.default_sessions_dir(),
        log_file=logging_setup.log_file, log_level_override=logging_setup.env_override, log=FileAppLog())


class SettingsProvider(Provider):
    """Gives the settings to who asks for them."""
    @provide(scope=Scope.APP)
    def service(self) -> SettingsService:
        """The settings.

        Returns:
            The service, one for the app.
        """
        return build_settings()
