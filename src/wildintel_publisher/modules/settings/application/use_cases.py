"""The use cases of the settings."""
from __future__ import annotations

import builtins
from collections.abc import Callable
from pathlib import Path
from typing import Any

from wildintel_publisher.modules.settings.domain import rules
from wildintel_publisher.modules.settings.domain.models import ConfigInfo
from wildintel_publisher.modules.settings.domain.ports import AppLog, SettingsFiles, SettingsService


class SettingsUseCases(SettingsService):
    """The settings over their files. See ``SettingsService``."""
    def __init__(
        self, files: SettingsFiles, default_reports_dir: Callable[[], Path], default_sessions_dir: Callable[[], Path],
        log_file: Callable[[], Path], log_level_override: Callable[[], str | None], log: AppLog,
    ) -> None:
        """Puts the use cases together.

        Args:
            log: The app's log.
            files: The settings files.
            default_reports_dir: Gives the app's own folder of reports.
            default_sessions_dir: Gives the app's own folder of sessions.
            log_file: Gives the log file.
            log_level_override: Gives the log level the environment forces, or None.
        """
        self._log = log
        self._files = files
        self._default_reports_dir, self._default_sessions_dir = default_reports_dir, default_sessions_dir
        self._log_file, self._log_level_override = log_file, log_level_override

    def load(self, config_file: Path | None = None) -> Any:
        """See ``SettingsService.load``."""
        return self._files.read(config_file or self.active_config_file())

    def save(self, settings: Any, config_file: Path | None = None) -> None:
        """See ``SettingsService.save``."""
        self._files.write(config_file or self.active_config_file(), settings)

    def replace(self, settings: Any) -> None:
        """See ``SettingsService.replace``."""
        saved = self.load()
        for section, fields in self._files.secret_fields().items():
            if section == "S3.remotes":
                saved_remotes = {remote.id: remote for remote in saved.S3.remotes}
                for remote in settings.S3.remotes:
                    if remote.id in saved_remotes:
                        rules.keep_blank_secrets(remote, saved_remotes[remote.id], fields)
            else:
                rules.keep_blank_secrets(getattr(settings, section), getattr(saved, section), fields)
        self.save(settings)

    def public(self, settings: Any = None) -> dict[str, Any]:
        """See ``SettingsService.public``."""
        data = rules.mask_secrets(self._files.dump(settings or self.load()), self._files.secret_fields())
        data["GENERAL"].update(
            log_file=str(self._log_file()), log_level_override=self._log_level_override(),
            config_file=str(self.active_config_file()), default_reports_dir=str(self._default_reports_dir()),
            default_sessions_dir=str(self._default_sessions_dir()),
        )
        return data

    def set_show_welcome(self, show: bool) -> None:
        """See ``SettingsService.set_show_welcome``."""
        settings = self.load()
        settings.GENERAL.show_welcome = show
        self.save(settings)

    def secret_fields(self) -> dict[str, builtins.list[str]]:
        """See ``SettingsService.secret_fields``."""
        return self._files.secret_fields()

    def _config_ids(self) -> builtins.list[str]:
        """The ids of every config.

        Returns:
            The default one and then the extra ones.
        """
        return [rules.DEFAULT_CONFIG_ID, *(i for i in self._files.extra_ids() if i != rules.DEFAULT_CONFIG_ID)]

    def active_config_id(self) -> str:
        """See ``SettingsService.active_config_id``."""
        chosen = self._files.chosen_id()
        return chosen if chosen in self._config_ids() else rules.DEFAULT_CONFIG_ID

    def active_config_file(self) -> Path:
        """See ``SettingsService.active_config_file``."""
        return self._files.path(self.active_config_id())

    def list_configs(self) -> builtins.list[ConfigInfo]:
        """See ``SettingsService.list_configs``."""
        active = self.active_config_id()
        return [
            ConfigInfo(
                id=i, name=rules.DEFAULT_CONFIG_NAME if i == rules.DEFAULT_CONFIG_ID else i,
                path=str(self._files.path(i)), active=i == active,
            )
            for i in self._config_ids()
        ]

    def create_config(self, name: str) -> str:
        """See ``SettingsService.create_config``."""
        config_id = rules.new_config_id(name, self._config_ids())
        self._files.write(self._files.path(config_id), self._files.defaults())
        return config_id

    def set_active_config(self, config_id: str) -> None:
        """See ``SettingsService.set_active_config``."""
        self.config_file_for(config_id)
        self._files.choose(config_id)

    def config_file_for(self, config_id: str) -> Path:
        """See ``SettingsService.config_file_for``."""
        if config_id not in self._config_ids():
            raise KeyError(config_id)
        return self._files.path(config_id)

    def saved_config_file(self, config_id: str) -> Path | None:
        """See ``SettingsService.saved_config_file``."""
        path = self.config_file_for(config_id)
        return path if self._files.exists(path) else None

    def reports_dir(self, settings: Any = None) -> Path:
        """See ``SettingsService.reports_dir``."""
        custom = (settings or self.load()).GENERAL.reports_dir
        return Path(custom).expanduser() if custom else self._default_reports_dir()

    def sessions_dir(self, settings: Any = None) -> Path:
        """See ``SettingsService.sessions_dir``."""
        custom = (settings or self.load()).GENERAL.sessions_dir
        return Path(custom).expanduser() if custom else self._default_sessions_dir()

    def log_snapshot(self) -> tuple[str, bytes] | None:
        """See ``SettingsService.log_snapshot``."""
        return self._log.snapshot()

    def clear_log(self) -> int:
        """See ``SettingsService.clear_log``."""
        return self._log.clear()

    def apply_log_level(self) -> None:
        """See ``SettingsService.apply_log_level``."""
        self._log.apply_level()
