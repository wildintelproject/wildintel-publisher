"""The source of a "software" product: a git clone."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.sources.application.tasks import BackgroundFetches
from wildintel_publisher.modules.sources.domain.naming import repository_slug
from wildintel_publisher.modules.sources.domain.ports import GitRepositories, SoftwareSourceService, SourceFiles


class SoftwareSourceUseCases(SoftwareSourceService):
    def __init__(self, git: GitRepositories, files: SourceFiles, tasks: BackgroundFetches) -> None:
        self._git, self._files, self._tasks = git, files, tasks

    def clone(self, url: str, output_dir: Path, *, clear_cache: bool = False) -> Path:
        destination = output_dir / repository_slug(url)
        if clear_cache:
            self._files.remove(destination)
        if not self._files.has_content(destination):
            self._git.clone(url, destination)
        return destination

    def _clone(self, task_id: str, params: dict, output_dir: Path, *, record_start: bool) -> None:
        self._tasks.launch(
            task_id, params, output_dir, lambda: self.clone(params["url"], output_dir, clear_cache=params["clear_cache"]),
            record_start=record_start,
        )

    def start_clone(self, url: str, *, clear_cache: bool = False) -> str:
        task_id, output_dir = self._tasks.new_task()
        self._clone(task_id, {"url": url, "clear_cache": clear_cache}, output_dir, record_start=True)
        return task_id

    def resume_clone(self, task_id: str) -> str:
        fetch = self._tasks.manifest_of(task_id, "git clone")
        self._clone(task_id, fetch["params"], Path(fetch["output_dir"]), record_start=False)
        return task_id

    def clone_status(self, task_id: str) -> dict[str, Any] | None:
        return self._tasks.status(task_id)
