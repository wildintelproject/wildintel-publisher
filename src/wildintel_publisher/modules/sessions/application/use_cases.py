"""The use cases of the sessions."""
from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from wildintel_publisher.modules.sessions.domain import manifest as rules
from wildintel_publisher.modules.sessions.domain.ports import InvalidSessionId, KeptSessions, SessionsService


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SessionsUseCases(SessionsService):
    def __init__(self, kept: KeptSessions, now: Callable[[], datetime] = _utc_now) -> None:
        self._kept, self._now = kept, now

    def new_task_id(self) -> str:
        return str(uuid.uuid4())

    def _checked(self, task_id: str) -> str:
        if not rules.is_session_id(task_id):
            raise InvalidSessionId(f"{task_id!r} isn't a session.")
        return task_id

    def session_dir(self, task_id: str) -> Path:
        return self._kept.folder(self._checked(task_id))

    def read_manifest(self, task_id: str) -> dict[str, Any] | None:
        return self._kept.read(task_id) if rules.is_session_id(task_id) else None

    def write_manifest(self, task_id: str, manifest: dict[str, Any]) -> None:
        self._kept.write(self._checked(task_id), manifest)

    def write_fetch_phase(
        self, task_id: str, *, product_type: str, source_type: str, fetch: dict, status: str, error: str | None,
    ) -> None:
        self.write_manifest(task_id, rules.with_fetch_phase(
            self.read_manifest(task_id) or {}, task_id=task_id, now=self._now().isoformat(), product_type=product_type,
            source_type=source_type, fetch=fetch, status=status, error=error,
        ))

    def write_preprocessing_phase(self, task_id: str, *, status: str, error: str | None, choices: dict) -> None:
        existing = self.read_manifest(task_id)
        if existing is not None:
            self._kept.write(task_id, rules.with_preprocessing_phase(existing, status=status, error=error, choices=choices))

    def list_sessions(self) -> list[dict[str, Any]]:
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

    def discard_session(self, task_id: str) -> None:
        if rules.is_session_id(task_id):
            self._kept.remove(task_id)
