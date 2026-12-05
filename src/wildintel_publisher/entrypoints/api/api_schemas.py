"""The answers of the routes that belong to no module: the app's health and version, and the folders of this machine."""
from wildintel_publisher.shared.answers import ExactAnswer


class HealthAnswer(ExactAnswer):
    status: str


class VersionAnswer(ExactAnswer):
    current: str


class VersionCheckAnswer(ExactAnswer):
    current: str
    latest: str | None
    update_available: bool
    release_url: str | None
    download_url: str | None
    # Why it could not be found out: not the same as being up to date.
    error: str | None


class FolderEntry(ExactAnswer):
    name: str
    path: str


class BrowseAnswer(ExactAnswer):
    current: str
    parent: str | None
    dirs: list[FolderEntry]


class PickDirectoryAnswer(ExactAnswer):
    # None when the person cancels.
    path: str | None


class OpenDirectoryAnswer(ExactAnswer):
    opened: bool
