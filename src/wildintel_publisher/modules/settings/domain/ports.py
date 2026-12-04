"""The contract of the settings (SettingsService) and its port: the settings files.

The settings themselves are a record with an attribute per section, whose shape the adapter validates
(infrastructure.schema): the domain and the use cases only pass it along and read what they need."""
from __future__ import annotations

import builtins
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from wildintel_publisher.modules.settings.domain.models import ConfigInfo


class SettingsService(ABC):
    """All that the module of the settings offers."""

    @abstractmethod
    def load(self, config_file: Path | None = None) -> Any:
        """The settings of a file — the active config's by default —, written with the default values if it is not there."""

    @abstractmethod
    def save(self, settings: Any, config_file: Path | None = None) -> None:
        """Writes the settings whole."""

    @abstractmethod
    def replace(self, settings: Any) -> None:
        """Saves the settings as sent from a form: a secret left blank keeps the saved one (an S3 remote's, by its id)."""

    @abstractmethod
    def secret_fields(self) -> dict[str, builtins.list[str]]:
        """The secret fields of each section that has any; "S3.remotes" for those of each S3 remote."""

    @abstractmethod
    def active_config_id(self) -> str:
        """The config in use: the one chosen, or the default one."""

    @abstractmethod
    def active_config_file(self) -> Path:
        """The file of the config in use."""

    @abstractmethod
    def list_configs(self) -> builtins.list[ConfigInfo]:
        """Every config, the one in use flagged."""

    @abstractmethod
    def create_config(self, name: str) -> str:
        """A new config with the default values, not made active. Its id.

        Raises:
            ValueError: if `name` has no letters or digits.
        """

    @abstractmethod
    def set_active_config(self, config_id: str) -> None:
        """Raises:
            KeyError: if there's no config with that id.
        """

    @abstractmethod
    def config_file_for(self, config_id: str) -> Path:
        """Raises:
            KeyError: if there's no config with that id.
        """

    @abstractmethod
    def saved_config_file(self, config_id: str) -> Path | None:
        """The file of a config, or None if it was never written.

        Raises:
            KeyError: if there's no config with that id.
        """

    @abstractmethod
    def reports_dir(self, settings: Any = None) -> Path:
        """Where the reports go: the folder of the settings, or the app's own."""

    @abstractmethod
    def sessions_dir(self, settings: Any = None) -> Path:
        """Where the sessions are kept: the folder of the settings, or the app's own."""


class SettingsFiles(ABC):
    """The settings files: the default one, the extra ones and which is chosen."""

    @abstractmethod
    def path(self, config_id: str) -> Path:
        """The file of a config."""

    @abstractmethod
    def exists(self, path: Path) -> bool:
        """Whether that settings file is written."""

    @abstractmethod
    def extra_ids(self) -> list[str]:
        """The configs besides the default one."""

    @abstractmethod
    def chosen_id(self) -> str | None:
        """The config chosen, if one was."""

    @abstractmethod
    def choose(self, config_id: str) -> None:
        """Remembers the config chosen."""

    @abstractmethod
    def read(self, path: Path) -> Any:
        """The settings of a file, written with the default values first if it is not there."""

    @abstractmethod
    def write(self, path: Path, settings: Any) -> None:
        """Writes the settings whole."""

    @abstractmethod
    def defaults(self) -> Any:
        """The settings with every default value."""

    @abstractmethod
    def secret_fields(self) -> dict[str, list[str]]:
        """See SettingsService.secret_fields."""
