"""The sessions as folders of the sessions folder, each with its session.json."""
from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

from wildintel_publisher.shared import atomic
from wildintel_publisher.modules.sessions.domain.ports import KeptSessions

MANIFEST_FILENAME = "session.json"


class SessionFiles(KeptSessions):
    """KeptSessions over a folder, asked each time, so that a change of the settings is seen at once."""

    def __init__(self, root: Callable[[], Path]) -> None:
        """Builds them.

        Args:
            root: Says where the sessions folder is.
        """
        self._root = root

    def folder(self, task_id: str) -> Path:
        """See ``KeptSessions.folder``."""
        return self._root() / task_id

    def ids(self) -> list[str]:
        """See ``KeptSessions.ids``."""
        root = self._root()
        return [entry.name for entry in sorted(root.iterdir())] if root.is_dir() else []

    def read(self, task_id: str) -> dict[str, Any] | None:
        """See ``KeptSessions.read``."""
        path = self.folder(task_id) / MANIFEST_FILENAME
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None

    def write(self, task_id: str, manifest: dict[str, Any]) -> None:
        """See ``KeptSessions.write``."""
        folder = self.folder(task_id)
        folder.mkdir(parents=True, exist_ok=True)
        atomic.write_text(folder / MANIFEST_FILENAME, json.dumps(manifest, indent=2, ensure_ascii=False))

    def remove(self, task_id: str) -> None:
        """See ``KeptSessions.remove``."""
        shutil.rmtree(self.folder(task_id), ignore_errors=True)
