"""The source of a "software" product: a git clone."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.sources.application.tasks import BackgroundFetches
from wildintel_publisher.modules.sources.domain.naming import repository_slug
from wildintel_publisher.modules.sources.domain.ports import GitRepositories, SoftwareSourceService, SourceFiles
from wildintel_publisher.shared.urls import public_url


class SoftwareSourceUseCases(SoftwareSourceService):
    """A git repository as a source. See ``SoftwareSourceService``."""
    def __init__(self, git: GitRepositories, files: SourceFiles, tasks: BackgroundFetches) -> None:
        """Puts the use cases together.

        Args:
            git: git.
            files: The files of the sources.
            tasks: The fetches in the background.
        """
        self._git, self._files, self._tasks = git, files, tasks

    def clone(self, url: str, output_dir: Path, *, clear_cache: bool = False) -> Path:
        """See ``SoftwareSourceService.clone``."""
        destination = output_dir / repository_slug(url)
        if clear_cache:
            self._files.remove(destination)
        if not self._files.has_content(destination):
            self._git.clone(url, destination)
        return destination

    def _clone(self, task_id: str, params: dict, output_dir: Path, *, record_start: bool) -> None:
        """Launches a clone.

        Args:
            task_id: The session.
            params: What it was asked for.
            output_dir: Its folder.
            record_start: Write it in the session now.
        """
        # What the session keeps has no token: resuming the clone of a private one needs a git credential helper.
        kept = {**params, "url": public_url(params["url"])} if "url" in params else params
        self._tasks.launch(
            task_id, kept, output_dir, lambda: self.clone(params["url"], output_dir, clear_cache=params["clear_cache"]),
            record_start=record_start,
        )

    def start_clone(self, url: str, *, clear_cache: bool = False) -> str:
        """See ``SoftwareSourceService.start_clone``."""
        task_id, output_dir = self._tasks.new_task()
        self._clone(task_id, {"url": url, "clear_cache": clear_cache}, output_dir, record_start=True)
        return task_id

    def resume_clone(self, task_id: str) -> str:
        """See ``SoftwareSourceService.resume_clone``."""
        fetch = self._tasks.manifest_of(task_id, "git clone")
        self._clone(task_id, fetch["params"], Path(fetch["output_dir"]), record_start=False)
        return task_id

    def clone_status(self, task_id: str) -> dict[str, Any] | None:
        """See ``SoftwareSourceService.clone_status``."""
        return self._tasks.status(task_id)
