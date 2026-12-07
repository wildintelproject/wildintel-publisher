"""The records as one JSON file each, checked with Pydantic."""
from __future__ import annotations

import logging
import re
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, ValidationError

from wildintel_publisher.modules.publications.domain.ports import RecordStore
from wildintel_publisher.shared import atomic

logger = logging.getLogger(__name__)

# No dots nor separators: an id names a file inside the folder.
_ID = re.compile(r"[0-9a-f]{32}")


class _Target(BaseModel):
    """One repository of one version."""
    model_config = ConfigDict(extra="allow")
    repo: Literal["hfh", "zenodo", "b2share", "gbif"]
    id: Optional[str] = None
    environment: Optional[Literal["sandbox", "production"]] = None
    url: Optional[str] = None
    doi: Optional[str] = None
    pid: Optional[str] = None


class _Version(BaseModel):
    """One publication."""
    model_config = ConfigDict(extra="allow")
    version: Optional[str] = None
    published_at: Optional[str] = None
    counts: dict[str, int] = {}
    targets: list[_Target]


class _Record(BaseModel):
    """What a file holds. Keys a newer version of the app adds are kept."""
    model_config = ConfigDict(extra="allow")
    id: str
    product_type: str
    title: str
    sandbox: bool
    source: Optional[dict[str, Any]] = None
    changes: dict[str, dict[str, dict[str, Any]]] = {}
    options: dict[str, Any] = {}
    recipe: Optional[dict[str, Any]] = None
    versions: list[_Version]
    created_at: str
    updated_at: str


class RecordFiles(RecordStore):
    """``RecordStore`` over a folder."""

    def __init__(self, folder: Callable[[], Path]) -> None:
        """Sets up the store.

        Args:
            folder: Gives the folder, made when something is written.
        """
        self._folder = folder

    def _path(self, record_id: str) -> Optional[Path]:
        """The file of a record.

        Args:
            record_id: Its id.

        Returns:
            The path, or None if the text cannot be an id.
        """
        return self._folder() / f"{record_id}.json" if _ID.fullmatch(record_id) else None

    def _read(self, path: Path) -> Optional[dict]:
        """Reads a file.

        Args:
            path: The file.

        Returns:
            The record, or None if it is not one; that is logged and the file is left as it is.
        """
        try:
            return _Record.model_validate_json(path.read_text(encoding="utf-8")).model_dump(mode="json")
        except (OSError, UnicodeDecodeError, ValidationError) as exc:
            logger.warning("Could not read the record of publication %s: %s", path, exc)
            return None

    def all(self) -> list[dict]:
        """See ``RecordStore.all``."""
        folder = self._folder()
        if not folder.is_dir():
            return []
        found = (self._read(path) for path in sorted(folder.glob("*.json")) if _ID.fullmatch(path.stem))
        return [record for record in found if record is not None]

    def get(self, record_id: str) -> Optional[dict]:
        """See ``RecordStore.get``."""
        path = self._path(record_id)
        return self._read(path) if path is not None and path.is_file() else None

    def _checked(self, record: dict) -> tuple[_Record, Path]:
        """A record validated, and its file.

        Args:
            record: The record.

        Returns:
            Both.

        Raises:
            ValueError: it is not a record, or its id cannot name one.
        """
        checked = _Record.model_validate(record)  # its error is a ValueError
        path = self._path(checked.id)
        if path is None:
            raise ValueError(f"{checked.id!r} is not the id of a record.")
        return checked, path

    def check(self, record: dict) -> None:
        """See ``RecordStore.check``."""
        self._checked(record)

    def save(self, record: dict) -> None:
        """See ``RecordStore.save``."""
        checked, path = self._checked(record)
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(path, checked.model_dump_json(indent=2))

    def delete(self, record_id: str) -> None:
        """See ``RecordStore.delete``."""
        path = self._path(record_id)
        if path is not None:
            path.unlink(missing_ok=True)

    def new_id(self) -> str:
        """See ``RecordStore.new_id``."""
        return uuid.uuid4().hex
