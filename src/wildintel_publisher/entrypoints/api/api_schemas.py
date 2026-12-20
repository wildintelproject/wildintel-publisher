"""What the routes that belong to no module take and answer: the app's health and version, and the folders of this machine."""
from typing import Literal

from pydantic import BaseModel

from wildintel_publisher.shared.answers import ExactAnswer


class HealthAnswer(ExactAnswer):
    """That the app answers."""
    status: Literal["ok"]


class VersionAnswer(ExactAnswer):
    """The version that runs."""
    current: str


class VersionCheckAnswer(ExactAnswer):
    """Whether there is a newer version of the web app."""
    current: str
    latest: str | None
    update_available: bool
    release_url: str | None
    download_url: str | None
    # Why it could not be found out: not the same as being up to date.
    error: str | None


class OpenDirectoryRequest(BaseModel):
    """A folder to open."""
    path: str


class PickDirectoryRequest(BaseModel):
    """Where to open the folder picker."""
    initial_path: str | None = None
    title: str | None = None
    ndjson: bool = False  # a file dialog: an NDJSON file may be chosen too


class FolderEntry(ExactAnswer):
    """A folder of the picker."""
    name: str
    path: str


class BrowseAnswer(ExactAnswer):
    """A folder, its parent and the folders inside it."""
    current: str
    parent: str | None
    dirs: list[FolderEntry]
    files: list[FolderEntry] | None = None


class PickDirectoryAnswer(ExactAnswer):
    # None when the person cancels.
    """The folder chosen in the dialog."""
    path: str | None


class OpenDirectoryAnswer(ExactAnswer):
    """That the folder was shown."""
    opened: bool
