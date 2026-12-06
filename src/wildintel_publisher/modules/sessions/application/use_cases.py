"""The use cases of the sessions."""
from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from wildintel_publisher.modules.sessions.domain import manifest as rules
from wildintel_publisher.modules.sessions.domain.ports import InvalidSessionId, KeptSessions, SessionsService
from wildintel_publisher.shared.errors import AlreadyRunning


def _utc_now() -> datetime:
    """The time now.

    Returns:
        It, in UTC.
    """
    return datetime.now(timezone.utc)


class SessionsUseCases(SessionsService):
    """The use cases of the sessions: ``SessionsService``."""
    def __init__(self, kept: KeptSessions, now: Callable[[], datetime] = _utc_now) -> None:
        """Builds the use cases.

        Args:
            kept: Where the sessions are kept.
            now: The clock.
        """
        self._kept, self._now = kept, now

    def new_task_id(self) -> str:
        """See ``SessionsService.new_task_id``. A random UUID."""
        return str(uuid.uuid4())

    def _checked(self, task_id: str) -> str:
        """Checks an id before it names a folder.

        Args:
            task_id: The id.

        Returns:
            The same id.

        Raises:
            InvalidSessionId: It is not the id of a session.
        """
        if not rules.is_session_id(task_id):
            raise InvalidSessionId(f"{task_id!r} isn't a session.")
        return task_id

    def session_dir(self, task_id: str) -> Path:
        """See ``SessionsService.session_dir``."""
        return self._kept.folder(self._checked(task_id))

    def read_manifest(self, task_id: str) -> dict[str, Any] | None:
        """See ``SessionsService.read_manifest``."""
        return self._kept.read(task_id) if rules.is_session_id(task_id) else None

    def write_manifest(self, task_id: str, manifest: dict[str, Any]) -> None:
        """See ``SessionsService.write_manifest``."""
        self._kept.write(self._checked(task_id), manifest)

    def write_fetch_phase(
        self, task_id: str, *, product_type: str, source_type: str, fetch: dict, status: str, error: str | None,
    ) -> None:
        """See ``SessionsService.write_fetch_phase``."""
        self.write_manifest(task_id, rules.with_fetch_phase(
            self.read_manifest(task_id) or {}, task_id=task_id, now=self._now().isoformat(), product_type=product_type,
            source_type=source_type, fetch=fetch, status=status, error=error,
        ))

    def write_preprocessing_phase(self, task_id: str, *, status: str, error: str | None, choices: dict) -> None:
        """See ``SessionsService.write_preprocessing_phase``."""
        existing = self.read_manifest(task_id)
        if existing is not None:
            self._kept.write(task_id, rules.with_preprocessing_phase(existing, status=status, error=error, choices=choices))

    def list_sessions(self) -> list[dict[str, Any]]:
        """See ``SessionsService.list_sessions``."""
        sessions = []
        for task_id in self._kept.ids():
            manifest = self.read_manifest(task_id)
            if manifest is None:
                continue
            if rules.is_finished(manifest):   # a process that died before removing it
                self._kept.remove(task_id)
                continue
            sessions.append(manifest)
        return sessions

    def claim(self, task_id: str) -> Callable[[], None]:
        """See ``SessionsService.claim``."""
        if not rules.is_session_id(task_id):
            return lambda: None
        unlock = self._kept.lock(task_id)
        if unlock is None:
            raise AlreadyRunning(
                "This session is in use, here or in another window of the app — wait for it to finish, or stop it first."
            )
        return unlock

    def discard_session(self, task_id: str) -> None:
        """See ``SessionsService.discard_session``."""
        if not rules.is_session_id(task_id):
            return
        release = self.claim(task_id)
        try:
            self._kept.remove(task_id)
        finally:
            release()
