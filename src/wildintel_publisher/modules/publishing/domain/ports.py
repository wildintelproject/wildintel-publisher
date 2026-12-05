"""The contract of publishing to several repositories, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Optional

from wildintel_publisher.modules.publishing.domain.doi import RepoIdentifier
from wildintel_publisher.modules.publishing.domain.previous import Citation, PreviousVersion, Repo


class PublishingService(ABC):
    @abstractmethod
    def prepare_repos(
        self, repos: list[dict], *, version: str | None, timeout: int | None, dry_run: bool, input_dir: Path | None,
    ) -> list[dict]:
        """The configurations to start or resume a run with, from what the user chose.

        Raises:
            InvalidRequest: the repositories are in an order that cannot work.
            ValueError: a repository lacks a field or its credentials.
        """

    @abstractmethod
    def start(
        self, *, input_dir: Path, repos: list[dict], primary_doi_source: str | None, dry_run: bool = False,
        media_dir: Path | None = None, task_id: str | None = None,
    ) -> str:
        """Publishes to `repos`, in order, in the background (needs a running event loop). `task_id` reuses the session
        an earlier fetch or preprocessing made."""

    @abstractmethod
    def resume(self, task_id: str, repos: list[dict]) -> str:
        """Goes on with an interrupted run: the same repositories in the same order, with their credentials again."""

    @abstractmethod
    def cancel(self, task_id: str) -> bool:
        """Stops before the next upload or release; what is released stays. False if no such run is going."""

    @abstractmethod
    def status(self, task_id: str) -> dict[str, Any] | None: ...

    @abstractmethod
    def unfinished_sessions(self) -> list[dict[str, Any]]: ...

    @abstractmethod
    def discard_session(self, task_id: str) -> None: ...

    @abstractmethod
    def keep_report(self, task: dict, *, input_dir: Path, dry_run: bool) -> None:
        """Leaves the report of a run with the others; never raises."""

    @abstractmethod
    def collect_identifiers(self, outputs: dict[str, Path]) -> list[RepoIdentifier]: ...

    @abstractmethod
    def populate(
        self, outputs: dict[str, Path], *, primary_doi_source: Optional[str] = None,
        checksums_paths: Optional[dict[str, Path]] = None,
    ) -> dict[str, bool]:
        """Writes in each repository's citation the DOIs of the others; {repo: whether its files changed}."""

    @abstractmethod
    def find_previous_version(self, repo: Repo, identifier: str) -> PreviousVersion:
        """Follows the links between repositories from one identifier (an id, URL or DOI).

        Raises:
            ValueError: the identifier is not one of that repository.
            RuntimeError: that repository cannot be read; failures of the others are only warnings.
        """


class PublicationFiles(ABC):
    """The folders of a run."""

    @abstractmethod
    def is_file(self, path: Path) -> bool: ...

    @abstractmethod
    def is_directory(self, path: Path) -> bool: ...

    @abstractmethod
    def is_inside(self, path: Path, folder: Path) -> bool: ...

    @abstractmethod
    def make_folder(self, path: Path) -> None: ...

    @abstractmethod
    def copy(self, source: Path, target: Path) -> None: ...

    @abstractmethod
    def remove_tree(self, path: Path) -> None:
        """Nothing happens if it is not there."""

    @abstractmethod
    def read_json(self, path: Path) -> dict: ...

    @abstractmethod
    def write_json(self, path: Path, data: dict) -> None: ...


class PublishedRepositories(ABC):
    """Reading what is already published (public addresses, and the Hub with the saved token)."""

    @abstractmethod
    def hub_tags(self, repo_id: str, token: str | None) -> list[str]: ...

    @abstractmethod
    def hub_citation(self, repo_id: str, token: str | None) -> Citation: ...

    @abstractmethod
    def citation(self, url: str) -> Citation:
        """An empty one if there is none at that address."""

    @abstractmethod
    def json(self, url: str) -> dict:
        """Raises RuntimeError if there is nothing there."""

    @abstractmethod
    def json_list(self, url: str) -> list: ...


class PublishingConfig(ABC):
    @abstractmethod
    def output_dir(self, repo: str) -> Path:
        """Where a repository leaves its files when the user chose no folder."""

    @abstractmethod
    def settings(self) -> Any:
        """The settings, read once for a run: the HFH, ZENODO and B2SHARE sections are given to each repository."""
