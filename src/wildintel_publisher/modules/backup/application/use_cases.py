"""The use cases of the backups."""
from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from typing import Optional

from wildintel_publisher.modules.backup.domain import archive as rules
from wildintel_publisher.modules.backup.domain.archive import BackupError
from wildintel_publisher.modules.backup.domain.ports import Archives, BackupService, Kept

logger = logging.getLogger(__name__)


class BackupUseCases(BackupService):
    """The contract of the backups over what is kept here."""

    def __init__(
        self, archives: Archives, kept: dict[str, Kept], *, app_version: Callable[[], str], now: Callable[[], datetime],
        folder_exists: Callable[[str], bool],
    ) -> None:
        """Builds the use cases.

        Args:
            archives: The zip files.
            kept: What is kept here, by kind (``rules.KINDS``).
            app_version: Gives the version of the app.
            now: The clock.
            folder_exists: Says whether a folder is in this computer.
        """
        self._archives, self._kept = archives, kept
        self._app_version, self._now, self._folder_exists = app_version, now, folder_exists

    def create(self, *, reports: bool) -> tuple[str, bytes]:
        """See ``BackupService.create``."""
        moment = self._now()
        files: dict[str, dict] = {}
        counts = {}
        for kind in rules.KINDS:
            found = self._kept[kind].all() if kind != "reports" or reports else {}
            counts[kind] = len(found)
            files.update({rules.entry_name(kind, item_id): content for item_id, content in found.items()})
        manifest = {
            "format": rules.FORMAT, "version": rules.VERSION, "app_version": self._app_version(),
            "created_at": moment.isoformat(timespec="seconds"), "counts": counts,
        }
        name = f"wildintel-publisher-backup-{moment.strftime('%Y%m%d-%H%M%S')}.zip"
        return name, self._archives.pack({rules.MANIFEST: manifest, **files})

    def _open(self, data: bytes) -> tuple[dict, list[tuple[str, str, dict]]]:
        """A backup checked whole.

        Args:
            data: The file.

        Returns:
            Its manifest and its items: kind, id and content.

        Raises:
            BackupError: any part of it cannot be restored.
        """
        files = self._archives.unpack(data)
        manifest = rules.checked_manifest(files.pop(rules.MANIFEST, None))
        items = []
        for name, content in sorted(files.items()):
            kind, item_id = rules.entry_of(name)
            self._kept[kind].check(item_id, content)
            items.append((kind, item_id, content))
        return manifest, items

    def _missing_folders(self, records: list[dict]) -> list[dict]:
        """The records whose source is a folder this computer does not have.

        Args:
            records: Records of publications.

        Returns:
            Their ``title`` and ``path``.
        """
        missing = []
        for record in records:
            source = record.get("source") or {}
            path = str((source.get("params") or {}).get("path") or "")
            if source.get("kind") == "local" and not self._folder_exists(path):
                missing.append({"title": str(record.get("title") or ""), "path": path})
        return missing

    def read(self, data: bytes) -> dict:
        """See ``BackupService.read``."""
        manifest, items = self._open(data)
        here = {kind: set(self._kept[kind].all()) for kind in rules.KINDS}
        return {
            "manifest": manifest,
            "items": [
                {"kind": kind, "id": item_id, "name": self._kept[kind].name(item_id, content), "here": item_id in here[kind]}
                for kind, item_id, content in items
            ],
            "missing_folders": self._missing_folders([content for kind, _, content in items if kind == "publications"]),
        }

    def restore(self, data: bytes, *, replace: bool) -> dict:
        """See ``BackupService.restore``."""
        _, items = self._open(data)
        here = {kind: set(self._kept[kind].all()) for kind in rules.KINDS}
        summary = {kind: {"added": 0, "replaced": 0, "kept": 0} for kind in rules.KINDS}
        undo: list[Callable[[], None]] = []
        records = []
        try:
            for kind, item_id, content in items:
                outcome = "added" if item_id not in here[kind] else "replaced" if replace else "kept"
                if outcome != "kept":
                    undo.append(self._kept[kind].put(item_id, content))
                    if kind == "publications":
                        records.append(content)
                summary[kind][outcome] += 1
        except Exception as exc:
            left = self._undo(undo)
            raise BackupError(
                f"The restoration failed: {exc}. " + (f"{left} changes could not be undone." if left else "Nothing was changed."),
            ) from exc
        return {"summary": summary, "missing_folders": self._missing_folders(records)}

    @staticmethod
    def _undo(steps: list[Callable[[], None]]) -> Optional[int]:
        """Undoes what was written, the last first.

        Args:
            steps: What undoes each write.

        Returns:
            How many could not be undone, or None.
        """
        failed = 0
        for step in reversed(steps):
            try:
                step()
            except Exception:
                logger.exception("Could not undo part of a restoration")
                failed += 1
        return failed or None
