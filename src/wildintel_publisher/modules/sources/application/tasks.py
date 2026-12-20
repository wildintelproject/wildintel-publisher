"""A source fetched in the background: its state is polled, and written in its session, so that it can be resumed."""
from __future__ import annotations

import asyncio
import threading
from pathlib import Path
from typing import Any, Callable

from wildintel_publisher.modules.sessions.domain.ports import SessionsService
from wildintel_publisher.shared.errors import AlreadyRunning, NotPrepared
from wildintel_publisher.shared import background


class BackgroundFetches:
    """The fetches of one source in the background: their state is polled, and written in their session."""
    def __init__(self, sessions: SessionsService, statuses: dict[str, dict[str, Any]], *, product_type: str, source_type: str) -> None:
        """Sets up the fetches of a source.

        Args:
            sessions: Where they are kept.
            statuses: The state of each task, in memory; shared by who builds this.
            product_type: The type of product they bring.
            source_type: The source.
        """
        self._sessions = sessions
        # In memory: one process, gone on restart. Kept by whoever builds this, so that every instance sees the same ones.
        self._statuses = statuses
        self._product_type, self._source_type = product_type, source_type
        self._running: set[threading.Thread] = set()

    def new_task(self) -> tuple[str, Path]:
        """A new session.

        Returns:
            Its id and the folder its source goes in.
        """
        task_id = self._sessions.new_task_id()
        return task_id, self._sessions.session_dir(task_id) / "source"

    def manifest_of(self, task_id: str, what: str) -> dict[str, Any]:
        """The fetch an interruption left.

        Args:
            task_id: The session.
            what: What it was, for the message.

        Returns:
            Its ``params`` and ``output_dir``.

        Raises:
            NotPrepared: the session has no fetch of this source.
        """
        manifest = self._sessions.read_manifest(task_id)
        if manifest is None or manifest.get("fetch", {}).get("source_type") != self._source_type:
            raise NotPrepared(f"No interrupted {what} session found for task {task_id!r}.")
        return manifest["fetch"]

    def record(self, task_id: str, fetch: dict, status: str, error: str | None = None) -> None:
        """Writes a fetch in its session.

        Args:
            task_id: The session.
            fetch: See ``fetch_record``.
            status: ``"running"``, ``"done"`` or ``"error"``.
            error: Why it failed.
        """
        self._sessions.write_fetch_phase(
            task_id, product_type=self._product_type, source_type=self._source_type, fetch=fetch, status=status, error=error,
        )

    def fetch_record(self, params: dict, output_dir: Path) -> dict:
        """What the session keeps of a fetch: never a credential.

        Args:
            params: What the fetch was asked for.
            output_dir: Its folder.

        Returns:
            The record, without ``input_dir`` yet.
        """
        return {"source_type": self._source_type, "params": params, "output_dir": str(output_dir), "input_dir": None}

    def launch(self, task_id: str, params: dict, output_dir: Path, work: Callable[[], Path], *, record_start: bool) -> None:
        """Starts a fetch in a thread. It needs a running event loop.

        Args:
            task_id: The session.
            params: What it was asked for.
            output_dir: Its folder.
            work: Fetches, and gives the folder of the source.
            record_start: Write it in the session now; not when it is resumed.

        Raises:
            AlreadyRunning: it is going, here or in another instance of the app: two would write into the same folder.
        """
        # Nothing is awaited between asking and marking it as going.
        if (self.status(task_id) or {}).get("status") == "running":
            raise AlreadyRunning("This download is already running — wait for it to finish.")
        release = self._sessions.claim(task_id)
        previous = self._statuses.get(task_id)
        coroutine = None
        try:
            self._statuses[task_id] = {"status": "running", "path": None, "error": None}
            if record_start:
                self.record(task_id, self.fetch_record(params, output_dir), "running")
            coroutine = self._run_claimed(release, task_id, params, output_dir, work)
            background.start(coroutine, self._running, name=task_id)
        except BaseException:
            # Not started: not left as going.
            if coroutine is not None:
                coroutine.close()
            if previous is None:
                self._statuses.pop(task_id, None)
            else:
                self._statuses[task_id] = previous
            release()
            raise

    async def _run_claimed(
        self, release: Callable[[], None], task_id: str, params: dict, output_dir: Path, work: Callable[[], Path],
    ) -> None:
        """A fetch, then the release of the claim on its session.

        Args:
            release: Releases the claim.
            task_id: The session.
            params: What it was asked for.
            output_dir: Its folder.
            work: Fetches.
        """
        try:
            await self._run(task_id, params, output_dir, work)
        finally:
            release()

    async def _run(self, task_id: str, params: dict, output_dir: Path, work: Callable[[], Path]) -> None:
        """Runs a fetch and writes how it ended; a failure is kept, not raised.

        Args:
            task_id: The session.
            params: What it was asked for.
            output_dir: Its folder.
            work: Fetches.
        """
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
        """How a fetch goes.

        Args:
            task_id: The session.

        Returns:
            Its ``status`` (``"running"``, ``"done"`` or ``"error"``), ``path`` and ``error``; None if the task is not known to this process.
        """
        status = self._statuses.get(task_id)
        # How it ended is said once the session says it too and is released: publishing it straight away must be possible.
        if status is not None and status["status"] != "running" and background.going(self._running, task_id):
            return {**status, "status": "running", "path": None, "error": None}
        return status
