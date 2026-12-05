"""The settings files as TOML, read with Dynaconf (environment variables WILDINTEL_PUBLISHER_* included).

They live in the app's folder of the user, not in the repository: Trapper's credentials belong to each machine."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import cast

from dynaconf import Dynaconf, loaders
from pydantic import BaseModel

from wildintel_publisher.modules.settings.domain.ports import SettingsFiles
from wildintel_publisher.modules.settings.domain.rules import DEFAULT_CONFIG_ID
from wildintel_publisher.modules.settings.infrastructure.schema import S3Remote, Settings


def _secrets(model: type[BaseModel]) -> list[str]:
    return [
        name for name, info in model.model_fields.items()
        if isinstance(info.json_schema_extra, dict) and info.json_schema_extra.get("secret")
    ]


class TomlSettingsFiles(SettingsFiles):
    """SettingsFiles: the default file, one .toml per extra config in a folder, and a pointer naming the one chosen —
    each asked every time."""

    def __init__(self, default_file: Callable[[], Path], configs_dir: Callable[[], Path], pointer: Callable[[], Path]) -> None:
        self._default_file, self._configs_dir, self._pointer = default_file, configs_dir, pointer

    def path(self, config_id: str) -> Path:
        return self._default_file() if config_id == DEFAULT_CONFIG_ID else self._configs_dir() / f"{config_id}.toml"

    def exists(self, path: Path) -> bool:
        """Whether the file is on disk."""
        return path.is_file()

    def extra_ids(self) -> list[str]:
        folder = self._configs_dir()
        return sorted(p.stem for p in folder.glob("*.toml")) if folder.is_dir() else []

    def chosen_id(self) -> str | None:
        try:
            return self._pointer().read_text(encoding="utf-8").strip()
        except OSError:
            return None

    def choose(self, config_id: str) -> None:
        self._pointer().parent.mkdir(parents=True, exist_ok=True)
        self._pointer().write_text(config_id, encoding="utf-8")

    def read(self, path: Path) -> Settings:
        if not path.exists():
            self.write(path, self.defaults())
        dynaconf_settings = Dynaconf(settings_files=[str(path)], envvar_prefix="WILDINTEL_PUBLISHER")
        return Settings.model_validate(dynaconf_settings.to_dict())

    def write(self, path: Path, settings: Settings) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        loaders.toml_loader.write(str(path), settings.model_dump(mode="json"), merge=False)

    def defaults(self) -> Settings:
        return Settings()

    def secret_fields(self) -> dict[str, list[str]]:
        # Every section is a model, so each annotation is one.
        found = {name: _secrets(cast(type[BaseModel], info.annotation)) for name, info in Settings.model_fields.items()}
        found["S3.remotes"] = _secrets(S3Remote)
        return {section: fields for section, fields in found.items() if fields}
