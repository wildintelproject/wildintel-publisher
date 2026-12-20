"""What is known of one run while it goes, shared by its phases."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from wildintel_publisher.shared.errors import NotPrepared


class Cancelled(Exception):
    """The user pressed Stop; raised only where stopping leaves nothing half done."""


@dataclass
class Job:
    """One run of a publication.

    Attributes:
        task: Its state, which the app shows while it goes: "status", "repos" (the state of each one), "error"…
        repos: The configuration of each repository, in the order they publish.
        input_dir: The product.
        session_dir: Where the run keeps what it needs to be resumed.
        primary_doi_source: The repository whose DOI a repository without its own cites first.
        dry_run: Whether nothing is published.
        persist: Writes the state of the run in its session; called after every change.
        build_dirs: The build folder of each repository, while it is needed.
        input_dirs: What each repository was given.
    """

    task: dict
    repos: list[dict]
    input_dir: Path
    session_dir: Path
    primary_doi_source: str | None
    dry_run: bool
    persist: Callable[[], None] = lambda: None
    build_dirs: dict[str, Path] = field(default_factory=dict)
    input_dirs: dict[str, Path] = field(default_factory=dict)

    def status_of(self, repo: str) -> dict:
        """The state of a repository.

        Args:
            repo: The repository.

        Returns:
            The record in the task, to be changed.
        """
        return self.task["repos"][repo]

    def config_of(self, repo: str) -> dict | None:
        """The configuration of a repository.

        Args:
            repo: The repository.

        Returns:
            It, or None if it is not part of the run.
        """
        return next((cfg for cfg in self.repos if cfg["repo"] == repo), None)

    def build_dir(self, repo: str) -> Path:
        """The build folder of a repository, which a resumed run may no longer find.

        Args:
            repo: The repository.

        Returns:
            The folder.

        Raises:
            NotPrepared: it is gone.
        """
        if repo not in self.build_dirs:
            raise NotPrepared(
                f"The prepared files of {repo} are no longer in the session: discard the session and publish again."
            )
        return self.build_dirs[repo]

    def check_not_cancelled(self) -> None:
        """Stops here if the user asked to.

        Raises:
            Cancelled: they did.
        """
        if self.task.get("cancel_requested"):
            raise Cancelled
