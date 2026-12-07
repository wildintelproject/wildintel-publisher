"""What a backup holds, taken from and given to the other modules through their contracts."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from wildintel_publisher.modules.backup.domain import archive as rules
from wildintel_publisher.modules.backup.domain.archive import BackupError
from wildintel_publisher.modules.backup.domain.ports import Kept
from wildintel_publisher.modules.publications.domain.ports import PublicationsService
from wildintel_publisher.modules.reports.domain.ports import ReportsService
from wildintel_publisher.modules.settings.domain.ports import SettingsService
from wildintel_publisher.shared import atomic


class KeptConfigs(Kept):
    """The settings files that were written."""

    def __init__(self, settings: SettingsService) -> None:
        """Builds it.

        Args:
            settings: The settings.
        """
        self._settings = settings

    def _files(self) -> dict[str, Path]:
        """The configs that have a file.

        Returns:
            Each file by its id.
        """
        found = {config.id: self._settings.saved_config_file(config.id) for config in self._settings.list_configs()}
        return {config_id: path for config_id, path in found.items() if path is not None}

    def all(self) -> dict[str, dict]:
        """See ``Kept.all``."""
        secrets = self._settings.secret_fields()
        return {
            config_id: rules.config_for_a_backup(self._settings.load(path).model_dump(mode="json"), secrets)
            for config_id, path in self._files().items()
        }

    def name(self, item_id: str, content: dict) -> str:
        """See ``Kept.name``."""
        return item_id

    def check(self, item_id: str, content: dict) -> None:
        """See ``Kept.check``."""
        try:
            type(self._settings.load()).model_validate(content)
        except ValueError as exc:
            raise BackupError(f"The config '{item_id}' of that backup is not valid: {exc}") from exc

    def put(self, item_id: str, content: dict) -> Callable[[], None]:
        """See ``Kept.put``."""
        known = {config.id for config in self._settings.list_configs()}
        created = item_id not in known
        config_id = self._settings.create_config(item_id) if created else item_id
        path = self._settings.config_file_for(config_id)
        before = path.read_text(encoding="utf-8") if not created and path.is_file() else None

        def undo() -> None:
            if before is None:
                path.unlink(missing_ok=True)
            else:
                atomic.write_text(path, before)

        try:
            current = self._settings.load(path)
            merged = rules.config_restored(current.model_dump(mode="json"), content, self._settings.secret_fields())
            self._settings.save(type(current).model_validate(merged), path)
        except Exception:
            undo()
            raise
        return undo


class KeptPublications(Kept):
    """The record of publications."""

    def __init__(self, publications: PublicationsService) -> None:
        """Builds it.

        Args:
            publications: The records.
        """
        self._publications = publications

    def all(self) -> dict[str, dict]:
        """See ``Kept.all``."""
        return {record["id"]: record for record in self._publications.list_records()}

    def name(self, item_id: str, content: dict) -> str:
        """See ``Kept.name``."""
        return str(content.get("title") or item_id)

    def check(self, item_id: str, content: dict) -> None:
        """See ``Kept.check``."""
        try:
            if content.get("id") != item_id:
                raise ValueError("its id is not the one of its file")
            self._publications.check_record(content)
        except ValueError as exc:
            raise BackupError(f"A record of that backup is not valid ({item_id}): {exc}") from exc

    def put(self, item_id: str, content: dict) -> Callable[[], None]:
        """See ``Kept.put``."""
        before = self.all().get(item_id)
        self._publications.put_record(content)

        def undo() -> None:
            if before is None:
                self._publications.forget(item_id)
            else:
                self._publications.put_record(before)

        return undo


class KeptReportsOfABackup(Kept):
    """The reports."""

    def __init__(self, reports: ReportsService) -> None:
        """Builds it.

        Args:
            reports: The reports.
        """
        self._reports = reports

    def all(self) -> dict[str, dict]:
        """See ``Kept.all``."""
        return {summary["id"]: self._reports.read(summary["id"]) for summary in self._reports.list() if summary.get("id")}

    def name(self, item_id: str, content: dict) -> str:
        """See ``Kept.name``."""
        return item_id

    def check(self, item_id: str, content: dict) -> None:
        """See ``Kept.check``."""
        try:
            if content.get("id") != item_id:
                raise ValueError("its id is not the one of its file")
            self._reports.check(content)
        except ValueError as exc:
            raise BackupError(f"A report of that backup is not valid ({item_id}): {exc}") from exc

    def put(self, item_id: str, content: dict) -> Callable[[], None]:
        """See ``Kept.put``."""
        before = self.all().get(item_id)
        self._reports.put(content)

        def undo() -> None:
            if before is None:
                self._reports.delete(item_id)
            else:
                self._reports.put(before)

        return undo
