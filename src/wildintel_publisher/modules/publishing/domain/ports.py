"""The contract of publishing to several repositories, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from wildintel_publisher.modules.products.domain.ports import CitationTexts
from wildintel_publisher.modules.publishing.domain.doi import RepoIdentifier
from wildintel_publisher.modules.publishing.domain.previous import Citation, PreviousVersion, Repo
from wildintel_publisher.modules.repositories.b2share.domain.ports import RecordLimits as B2ShareLimits
from wildintel_publisher.modules.repositories.zenodo.domain.ports import RecordLimits as ZenodoLimits
from wildintel_publisher.shared.environment import Environment
from wildintel_publisher.shared.documents import Document


class PublishingService(ABC):
    """All that publishing a product to several repositories offers."""
    @abstractmethod
    def prepare_repos(
        self, repos: list[Document], *, version: str | None, timeout: int | None, dry_run: bool, input_dir: Path | None,
    ) -> list[Document]:
        """The configurations to start or resume a run with, from what the user chose.

        Args:
            repos: What the user chose for each, in order.
            version: The version of the run.
            timeout: Seconds to wait for one image.
            dry_run: Whether nothing is published; no credential is asked for.
            input_dir: The product, if known.

        Returns:
            New configurations, completed with the saved credentials and folders.

        Raises:
            InvalidRequest: the repositories are in an order that cannot work.
            InvalidValue: a repository lacks a field.
            MissingCredentials: there is no token or password.
        """

    @abstractmethod
    def start(
        self, *, input_dir: Path, repos: list[Document], primary_doi_source: str | None, dry_run: bool = False,
        media_dir: Path | None = None, task_id: str | None = None,
    ) -> str:
        """Publishes to several repositories, in order, in the background. It needs a running event loop.

        Args:
            input_dir: The product.
            repos: The completed configurations.
            primary_doi_source: The repository whose DOI is the main one of those without their own.
            dry_run: Do everything but what publishes.
            media_dir: Where the local images really are, if not in ``input_dir``.
            task_id: The session an earlier fetch or preprocessing made, to go on in it.

        Returns:
            The id of the run.

        Raises:
            AlreadyRunning: the run of that session is going.
        """

    @abstractmethod
    def resume(self, task_id: str, repos: list[Document]) -> str:
        """Goes on with an interrupted run: the same repositories in the same order, with their credentials again.

        Args:
            task_id: The run, and its session.
            repos: The completed configurations.

        Returns:
            The id of the same run.

        Raises:
            AlreadyRunning: the run is going.
            NotPrepared: there is no such run, or its session cannot be resumed.
            InvalidRequest: the repositories are not the same ones, in the same order.
        """

    @abstractmethod
    def cancel(self, task_id: str) -> bool:
        """Stops a run before its next upload or release; what is released stays.

        Args:
            task_id: The run, and its session.

        Returns:
            False if no such run is going.
        """

    @abstractmethod
    def status(self, task_id: str) -> Document | None:
        """Where a run stands.

        Args:
            task_id: The run, and its session.

        Returns:
            Its ``status``, ``repos`` (the state of each one), ``error`` and dates; None if this process knows no such run.
        """

    @abstractmethod
    def unfinished_sessions(self) -> list[Document]:
        """The sessions that have not finished, of any phase.

        Returns:
            What each one keeps.
        """

    @abstractmethod
    def discard_session(self, task_id: str) -> None:
        """Removes a session for good.

        Args:
            task_id: The run, and its session.

        Raises:
            AlreadyRunning: its publication is going.
        """

    @abstractmethod
    def keep_report(self, task: Document, *, input_dir: Path, dry_run: bool) -> None:
        """Leaves the report of a run with the others; it never raises.

        Args:
            task: The state of the run.
            input_dir: The product.
            dry_run: Whether nothing was published.
        """

    @abstractmethod
    def collect_identifiers(self, outputs: dict[str, Path]) -> list[RepoIdentifier]:
        """The DOIs reserved in the folders of some repositories.

        Args:
            outputs: The folder of each repository.

        Returns:
            The ones there are.
        """

    @abstractmethod
    def populate(
        self, outputs: dict[str, Path], *, primary_doi_source: Optional[str] = None,
        checksums_paths: Optional[dict[str, Path]] = None,
    ) -> dict[str, bool]:
        """Writes in each repository's citation the DOIs of the others.

        Args:
            outputs: The folder of each repository.
            primary_doi_source: The repository whose DOI is the main one of those without their own.
            checksums_paths: The checksums file of each, if not in its folder.

        Returns:
            Whether the files of each repository changed.
        """

    @abstractmethod
    def find_previous_version(self, repo: Repo, identifier: str) -> PreviousVersion:
        """Finds what was published of an earlier version, following the links between repositories from one identifier.

        Args:
            repo: The repository of the identifier.
            identifier: An id, URL or DOI.

        Returns:
            What each repository that could be reached has; the failures of the others are warnings.

        Raises:
            InvalidValue: the identifier is not one of that repository.
            RepositoryError: that repository cannot be read.
        """


class PublicationFiles(ABC):
    """The folders of a run."""

    @abstractmethod
    def is_file(self, path: Path) -> bool:
        """Whether there is a file.

        Args:
            path: The path.

        Returns:
            True when so.
        """

    @abstractmethod
    def is_directory(self, path: Path) -> bool:
        """Whether there is a folder.

        Args:
            path: The path.

        Returns:
            True when so.
        """

    @abstractmethod
    def is_inside(self, path: Path, folder: Path) -> bool:
        """Whether a path is within a folder, links followed.

        Args:
            path: The path.
            folder: The folder.

        Returns:
            True when so.
        """

    @abstractmethod
    def make_folder(self, path: Path) -> None:
        """Makes a folder and its parents; nothing happens if it is there.

        Args:
            path: The folder.
        """

    @abstractmethod
    def copy(self, source: Path, target: Path) -> None:
        """Copies a file, making the folders of the target.

        Args:
            source: The file.
            target: Where to.
        """

    @abstractmethod
    def rename(self, source: Path, target: Path) -> None:
        """Gives a folder another name, in one step: it is there with all it holds or not at all.

        Args:
            source: The folder.
            target: Its new name, which is not there.
        """

    @abstractmethod
    def remove_tree(self, path: Path) -> None:
        """Removes a folder; nothing happens if it is not there.

        Args:
            path: The folder.
        """

    @abstractmethod
    def read_json(self, path: Path) -> Document:
        """Reads a JSON file.

        Args:
            path: The file.

        Returns:
            What it holds.
        """

    @abstractmethod
    def write_json(self, path: Path, data: Document) -> None:
        """Writes a JSON file whole.

        Args:
            path: The file.
            data: What to write.
        """


class PublishedRepositories(ABC):
    """Reading what is already published: public addresses, and the Hub with the saved token."""

    @abstractmethod
    def hub_tags(self, repo_id: str, token: str | None, kind: str) -> list[str]:
        """The tags of a repository of the Hub.

        Args:
            repo_id: ``owner/name``.
            token: A token, or None.
            kind: ``dataset`` or ``model``.

        Returns:
            Their names.
        """

    @abstractmethod
    def hub_citation(self, repo_id: str, token: str | None, kind: str) -> Citation:
        """The citation of a repository of the Hub.

        Args:
            repo_id: ``owner/name``.
            token: A token, or None.
            kind: ``dataset`` or ``model``.

        Returns:
            It; empty if it has none.
        """

    @abstractmethod
    def citation(self, url: str) -> Citation:
        """The citation at an address.

        Args:
            url: The address.

        Returns:
            It; empty if there is none there.
        """

    @abstractmethod
    def json(self, url: str) -> Document:
        """A JSON object at an address.

        Args:
            url: The address.

        Returns:
            It.

        Raises:
            RepositoryError: there is nothing there.
        """

    @abstractmethod
    def json_list(self, url: str) -> list[Document]:
        """A JSON list at an address.

        Args:
            url: The address.

        Returns:
            It; empty if what is there is not a list.
        """


@dataclass(frozen=True)
class RunSettings:
    """What each repository takes of the settings, so that none is handed the rest.

    Attributes:
        hfh: The texts of the citation.
        zenodo: The limits of a Zenodo record.
        b2share: The limits of a B2SHARE record.
    """

    hfh: CitationTexts
    zenodo: ZenodoLimits
    b2share: B2ShareLimits

    def of(self, repo: str) -> CitationTexts | ZenodoLimits | B2ShareLimits | None:
        """What one repository takes.

        Args:
            repo: The repository.

        Returns:
            Its own; None for one that takes nothing.
        """
        sections: dict[str, CitationTexts | ZenodoLimits | B2ShareLimits] = {
            "hfh": self.hfh, "zenodo": self.zenodo, "b2share": self.b2share,
        }
        return sections.get(repo)


class PublishingConfig(ABC):
    """What the settings say about publishing."""
    @abstractmethod
    def output_dir(self, repo: str) -> Path:
        """Where a repository leaves its files when the user chose no folder.

        Args:
            repo: The repository.

        Returns:
            The folder.
        """

    @abstractmethod
    def run_settings(self) -> RunSettings:
        """What the repositories take of the settings, read once for a run.

        Returns:
            It.
        """

    @abstractmethod
    def hub_token(self) -> str | None:
        """The saved token of Hugging Face Hub.

        Returns:
            It, or None.
        """

    @abstractmethod
    def default_environment(self, repo: Repo) -> Environment | None:
        """The environment chosen for a repository.

        Args:
            repo: ``zenodo``, ``b2share`` or ``gbif``.

        Returns:
            ``sandbox`` or ``production``; None if none is chosen.
        """
