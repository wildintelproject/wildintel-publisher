"""What the API of the backups answers."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from wildintel_publisher.shared.answers import Answer


class BackupItemAnswer(Answer):
    """One thing a backup holds."""
    kind: Literal["configs", "publications", "reports"]
    id: str
    name: str
    here: bool


class MissingFolderAnswer(Answer):
    """A source folder this computer does not have."""
    title: str
    path: str


class BackupManifestAnswer(Answer):
    """What a backup says of itself."""
    format: str
    version: int
    app_version: str = ""
    created_at: str = ""


class BackupContentsAnswer(Answer):
    """What a backup holds."""
    manifest: BackupManifestAnswer
    items: list[BackupItemAnswer]
    missing_folders: list[MissingFolderAnswer]


class RestoredAnswer(Answer):
    """What happened to one kind."""
    added: int
    replaced: int
    kept: int


class RestorationAnswer(Answer):
    """What a restoration did."""
    summary: dict[str, RestoredAnswer]
    missing_folders: list[MissingFolderAnswer]
