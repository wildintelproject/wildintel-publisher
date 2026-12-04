"""A source fetched in the background: its state is polled, and written in its session, so that it can be resumed."""
from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, Callable

from wildintel_publisher.modules.sessions.domain.ports import SessionsService
from wildintel_publisher.shared.errors import NotPrepared


class BackgroundFetches:
    def __init__(self, sessions: SessionsService, statuses: dict[str, dict[str, Any]], *, product_type: str, source_type: str) -> None:
        self._sessions = sessions
        # In memory: one process, gone on restart. Kept by whoever builds this, so that every instance sees the same ones.
        self._statuses = statuses
        self._product_type, self._source_type = product_type, source_type
        self._running: set[asyncio.Task] = set()

    def new_task(self) -> tuple[str, Path]:
        """A new session and the folder its source goes in."""
        task_id = self._sessions.new_task_id()
        return task_id, self._sessions.session_dir(task_id) / "source"

    def manifest_of(self, task_id: str, what: str) -> dict[str, Any]:
        """The fetch an interruption left, with its params and output_dir."""
        manifest = self._sessions.read_manifest(task_id)
        if manifest is None or manifest.get("fetch", {}).get("source_type") != self._source_type:
            raise NotPrepared(f"No interrupted {what} session found for task {task_id!r}.")
        return manifest["fetch"]

    def record(self, task_id: str, fetch: dict, status: str, error: str | None = None) -> None:
        self._sessions.write_fetch_phase(
            task_id, product_type=self._product_type, source_type=self._source_type, fetch=fetch, status=status, error=error,
        )

    def fetch_record(self, params: dict, output_dir: Path) -> dict:
        """What the session keeps of a fetch: never a credential."""
        return {"source_type": self._source_type, "params": params, "output_dir": str(output_dir), "input_dir": None}

    def launch(self, task_id: str, params: dict, output_dir: Path, work: Callable[[], Path], *, record_start: bool) -> None:
        self._statuses[task_id] = {"status": "running", "path": None, "error": None}
        if record_start:
            self.record(task_id, self.fetch_record(params, output_dir), "running")
        task = asyncio.create_task(self._run(task_id, params, output_dir, work))
        self._running.add(task)
        task.add_done_callback(self._running.discard)

    async def _run(self, task_id: str, params: dict, output_dir: Path, work: Callable[[], Path]) -> None:
        fetch = self.fetch_record(params, output_dir)
        try:
            path = await asyncio.to_thread(work)
            self._statuses[task_id] = {"status": "done", "path": str(path), "error": None}
            fetch["input_dir"] = str(path)
            self.record(task_id, fetch, "done")
        except Exception as exc:
            self._statuses[task_id] = {"status": "error", "path": None, "error": str(exc)}
            self.record(task_id, fetch, "error", str(exc))

    def status(self, task_id: str) -> dict[str, Any] | None:
        return self._statuses.get(task_id)
