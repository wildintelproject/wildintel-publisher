"""The contract of the settings (SettingsService) and its port: the settings files.

The settings themselves are a record with an attribute per section, whose shape the adapter validates
(infrastructure.schema): the domain and the use cases only pass it along and read what they need."""
from __future__ import annotations

import builtins
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from wildintel_publisher.modules.settings.domain.models import ConfigInfo
from wildintel_publisher.shared.documents import Document


class SettingsService(ABC):
    """All that the module of the settings offers."""

    @abstractmethod
    def load(self, config_file: Path | None = None) -> Any:
        """The settings of a file, written with the default values first if it is not there.

        Args:
            config_file: The file; the active config's by default.

        Returns:
            The settings, validated.
        """

    @abstractmethod
    def save(self, settings: Any, config_file: Path | None = None) -> None:
        """Writes the settings whole.

        Args:
            settings: What to write.
            config_file: The file; the active config's by default.
        """

    @abstractmethod
    def replace(self, settings: Any) -> None:
        """Saves the settings as sent from a form: a secret left blank keeps the saved one (an S3 remote's, by its id).

        Args:
            settings: What the form sends. Its blank secrets are filled with the saved ones, in place.
        """

    @abstractmethod
    def public(self, settings: Any = None) -> Document:
        """The settings as the web app gets them: each secret replaced by whether it is saved.

        Args:
            settings: The settings; those of the active config by default.

        Returns:
            Section by section, with ``has_<name>`` for each secret, and a few read-only values in ``GENERAL``: the log file,
            the level the environment forces, the file of the config and the default folders of reports and sessions.
        """

    @abstractmethod
    def set_show_welcome(self, show: bool) -> None:
        """Changes only whether the welcome page is shown when the app opens.

        Args:
            show: Whether it is.
        """

    @abstractmethod
    def secret_fields(self) -> dict[str, builtins.list[str]]:
        """The secret fields of the settings.

        Returns:
            The names by section, for each section that has any; ``"S3.remotes"`` for those of each S3 remote.
        """

    @abstractmethod
    def active_config_id(self) -> str:
        """The config in use.

        Returns:
            The one chosen, or the default one when none was, or it is gone.
        """

    @abstractmethod
    def active_config_file(self) -> Path:
        """The file of the config in use.

        Returns:
            Its path, written or not.
        """

    @abstractmethod
    def list_configs(self) -> builtins.list[ConfigInfo]:
        """Every config.

        Returns:
            Them, the default one first, the one in use flagged.
        """

    @abstractmethod
    def create_config(self, name: str) -> str:
        """Writes a new config with the default values, without making it active.

        Args:
            name: What the person calls it.

        Returns:
            Its id: the name made file-name safe, and unique.

        Raises:
            InvalidValue: if the name has no letters or digits.
        """

    @abstractmethod
    def set_active_config(self, config_id: str) -> None:
        """Makes a config the one in use.

        Args:
            config_id: Its id.

        Raises:
            KeyError: if there is no config with that id.
        """

    @abstractmethod
    def config_file_for(self, config_id: str) -> Path:
        """The file of a config.

        Args:
            config_id: Its id.

        Returns:
            Its path, written or not.

        Raises:
            KeyError: if there is no config with that id.
        """

    @abstractmethod
    def saved_config_file(self, config_id: str) -> Path | None:
        """The file of a config, if it was ever written.

        Args:
            config_id: Its id.

        Returns:
            Its path, or None.

        Raises:
            KeyError: if there is no config with that id.
        """

    @abstractmethod
    def reports_dir(self, settings: Any = None) -> Path:
        """Where the reports go.

        Args:
            settings: The settings to ask; the active config's by default.

        Returns:
            The folder the settings say, or the app's own.
        """

    @abstractmethod
    def sessions_dir(self, settings: Any = None) -> Path:
        """Where the sessions are kept.

        Args:
            settings: The settings to ask; the active config's by default.

        Returns:
            The folder the settings say, or the app's own.
        """

    @abstractmethod
    def log_snapshot(self) -> tuple[str, bytes] | None:
        """The app's log, to be downloaded.

        Returns:
            A name for it and its content; None if there is none yet.
        """

    @abstractmethod
    def apply_log_level(self) -> None:
        """Makes the log write at the level the settings and the environment say now."""

    @abstractmethod
    def clear_log(self) -> int:
        """Empties the app's log.

        Returns:
            How many files were deleted.
        """


class AppLog(ABC):
    """The port of the app's log."""

    @abstractmethod
    def snapshot(self) -> tuple[str, bytes] | None:
        """See ``SettingsService.log_snapshot``."""

    @abstractmethod
    def clear(self) -> int:
        """See ``SettingsService.clear_log``."""

    @abstractmethod
    def apply_level(self) -> None:
        """See ``SettingsService.apply_log_level``."""


class SettingsFiles(ABC):
    """The settings files: the default one, the extra ones and which is chosen."""

    @abstractmethod
    def path(self, config_id: str) -> Path:
        """The file of a config.

        Args:
            config_id: Its id.

        Returns:
            Its path, written or not.
        """

    @abstractmethod
    def exists(self, path: Path) -> bool:
        """Whether a settings file is written.

        Args:
            path: The file.

        Returns:
            True when it is.
        """

    @abstractmethod
    def extra_ids(self) -> list[str]:
        """The configs besides the default one.

        Returns:
            Their ids, sorted.
        """

    @abstractmethod
    def chosen_id(self) -> str | None:
        """The config that was chosen.

        Returns:
            Its id, which may be gone since; None if none was chosen.
        """

    @abstractmethod
    def choose(self, config_id: str) -> None:
        """Remembers the config chosen.

        Args:
            config_id: Its id.
        """

    @abstractmethod
    def read(self, path: Path) -> Any:
        """The settings of a file, written with the default values first if it is not there.

        Args:
            path: The file.

        Returns:
            The settings, validated.
        """

    @abstractmethod
    def write(self, path: Path, settings: Any) -> None:
        """Writes the settings whole, making its folder if needed.

        Args:
            path: The file.
            settings: What to write.
        """

    @abstractmethod
    def defaults(self) -> Any:
        """The settings with every default value.

        Returns:
            A record of its own at each call.
        """

    @abstractmethod
    def dump(self, settings: Any) -> Document:
        """The settings as plain data, section by section.

        Args:
            settings: The settings.

        Returns:
            Their values, a new dict at each call.
        """

    @abstractmethod
    def secret_fields(self) -> dict[str, list[str]]:
        """The secret fields of the settings.

        Returns:
            See ``SettingsService.secret_fields``.
        """
