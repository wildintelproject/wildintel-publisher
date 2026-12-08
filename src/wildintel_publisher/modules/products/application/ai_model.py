"""An AI model of a folder or a zip: a working copy for the session and its model.yaml."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.domain.envelope import AI_MODEL
from wildintel_publisher.modules.products.domain.ports import ModelFolders, ModelService
from wildintel_publisher.modules.products.domain.yolo_source import SOURCE_TYPES, source_kind
from wildintel_publisher.modules.sessions.domain.ports import SessionsService


class ModelUseCases(ModelService):
    """The models on disk, with the working copy in a session. See ``ModelService``."""

    def __init__(self, folders: ModelFolders, sessions: SessionsService) -> None:
        """Puts the use cases together.

        Args:
            folders: The models on disk.
            sessions: The sessions.
        """
        self._folders, self._sessions = folders, sessions

    def resolve_source(self, path: str, *, task_id: str | None = None) -> dict[str, Any]:
        """See ``ModelService.resolve_source``."""
        task_id = task_id or self._sessions.new_task_id()
        session = self._sessions.session_dir(task_id)
        output_dir = session / "source"
        path = path.strip()
        kind = source_kind(path)
        source_type = SOURCE_TYPES[kind]
        fetch = {
            "source_type": source_type, "params": {"url" if kind == "url" else "path": path},
            "output_dir": str(output_dir), "input_dir": None,
        }

        def keep(status: str, error: str | None) -> None:
            """Writes how the attempt went in the session.

            Args:
                status: ``done`` or ``error``.
                error: Why.
            """
            self._sessions.write_fetch_phase(
                task_id, product_type=AI_MODEL, source_type=source_type, fetch=fetch, status=status, error=error,
            )

        answer: dict[str, Any] = {"workingDir": None, "sourceDir": path, "datasetDir": None, "taskId": task_id}
        try:
            model = Path(path).expanduser() if kind == "folder" else self._folders.extract_source(path, session / "dataset")
            answer["datasetDir"] = str(model)
            working_dir = self._folders.create_working_copy(model, output_dir)
            fetch["input_dir"] = str(working_dir)
            keep("done", None)
            return {**answer, "status": "valid", "workingDir": str(working_dir), "error": None}
        except RuntimeError as exc:
            keep("error", str(exc))
            return {**answer, "status": "invalid", "error": str(exc)}

    def read_card(self, input_dir: Path) -> dict[str, Any]:
        """See ``ModelService.read_card``."""
        return {"card": self._folders.read_card(input_dir), "weights": self._folders.weights(input_dir)}

    def update_card(self, input_dir: Path, card: Any) -> None:
        """See ``ModelService.update_card``."""
        self._folders.write_card(input_dir, card)
