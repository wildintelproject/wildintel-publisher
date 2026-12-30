"""The settings files as TOML, read with Dynaconf (environment variables WILDINTEL_PUBLISHER_* included).

They live in the app's folder of the user, not in the repository: Trapper's credentials belong to each machine."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

from dynaconf import Dynaconf, loaders
from pydantic import BaseModel

from wildintel_publisher.modules.settings.domain.ports import SettingsFiles
from wildintel_publisher.modules.settings.domain.rules import DEFAULT_CONFIG_ID
from wildintel_publisher.modules.settings.infrastructure.schema import S3Remote, Settings


def _secrets(model: type[BaseModel]) -> list[str]:
    """The fields of a model marked as secret.

    Args:
        model: The model.

    Returns:
        The names of those with ``json_schema_extra={"secret": True}``.
    """
    return [
        name for name, info in model.model_fields.items()
        if isinstance(info.json_schema_extra, dict) and info.json_schema_extra.get("secret")
    ]


def _private(path: Path) -> None:
    """Leaves a settings file for its owner alone: it holds tokens and passwords.

    Args:
        path: The file.
    """
    try:
        if path.stat().st_mode & 0o077:
            path.chmod(0o600)
    except OSError:
        pass  # not ours to change, or a system without these permissions: it is read and written all the same


class TomlSettingsFiles(SettingsFiles):
    """``SettingsFiles`` as TOML: the default file, one ``.toml`` per extra config in a folder, and a pointer naming the
    one chosen, each asked every time.
    """

    def __init__(self, default_file: Callable[[], Path], configs_dir: Callable[[], Path], pointer: Callable[[], Path]) -> None:
        """Says where the files are.

        Args:
            default_file: Gives the file of the default config.
            configs_dir: Gives the folder of the extra ones.
            pointer: Gives the file that names the one chosen.
        """
        self._default_file, self._configs_dir, self._pointer = default_file, configs_dir, pointer

    def path(self, config_id: str) -> Path:
        """See ``SettingsFiles.path``."""
        return self._default_file() if config_id == DEFAULT_CONFIG_ID else self._configs_dir() / f"{config_id}.toml"

    def exists(self, path: Path) -> bool:
        """See ``SettingsFiles.exists``."""
        return path.is_file()

    def extra_ids(self) -> list[str]:
        """See ``SettingsFiles.extra_ids``."""
        folder = self._configs_dir()
        return sorted(p.stem for p in folder.glob("*.toml")) if folder.is_dir() else []

    def chosen_id(self) -> str | None:
        """See ``SettingsFiles.chosen_id``."""
        try:
            return self._pointer().read_text(encoding="utf-8").strip()
        except OSError:
            return None

    def choose(self, config_id: str) -> None:
        """See ``SettingsFiles.choose``."""
        self._pointer().parent.mkdir(parents=True, exist_ok=True)
        self._pointer().write_text(config_id, encoding="utf-8")

    def read(self, path: Path) -> Settings:
        """See ``SettingsFiles.read``.

        The environment variables ``WILDINTEL_PUBLISHER_*`` take priority over what the file says.
        """
        if not path.exists():
            self.write(path, self.defaults())
        _private(path)  # one written before, or by hand
        dynaconf_settings = Dynaconf(settings_files=[str(path)], envvar_prefix="WILDINTEL_PUBLISHER")
        return Settings.model_validate(dynaconf_settings.to_dict())

    def write(self, path: Path, settings: Settings) -> None:
        """See ``SettingsFiles.write``."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch(mode=0o600)  # there before anything secret is in it
        _private(path)
        loaders.toml_loader.write(str(path), settings.model_dump(mode="json"), merge=False)

    def dump(self, settings: Settings) -> dict[str, Any]:
        """See ``SettingsFiles.dump``."""
        return settings.model_dump(mode="json")

    def defaults(self) -> Settings:
        """See ``SettingsFiles.defaults``."""
        return Settings()

    def secret_fields(self) -> dict[str, list[str]]:
        # Every section is a model, so each annotation is one.
        """See ``SettingsFiles.secret_fields``."""
        found = {name: _secrets(cast(type[BaseModel], info.annotation)) for name, info in Settings.model_fields.items()}
        found["S3.remotes"] = _secrets(S3Remote)
        return {section: fields for section, fields in found.items() if fields}
