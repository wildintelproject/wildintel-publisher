"""Taking as source a folder, a zip or the address of a zip, for the products described by a card file."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

from wildintel_publisher.modules.products.domain.yolo_source import SOURCE_TYPES, source_kind, without_credentials
from wildintel_publisher.modules.sessions.domain.ports import SessionsService


class CardFolders(Protocol):
    """What the folders of such a product do with a source."""

    def extract_source(self, source: str, target: Path) -> Path:
        """Extracts a zip.

        Args:
            source: The zip file, or its address.
            target: Where.

        Returns:
            The folder of the product.
        """
        ...

    def create_working_copy(self, source: Path, target: Path) -> Path:
        """Makes the session's own copy.

        Args:
            source: The folder of the product.
            target: Where.

        Returns:
            ``target``.
        """
        ...


def resolve_card_source(
    folders: CardFolders, sessions: SessionsService, product_type: str, path: str, *, task_id: str | None,
) -> dict[str, Any]:
    """Makes the working copy of a source in a session and keeps how it went.

    Args:
        folders: The folders of the product.
        sessions: The sessions.
        product_type: The type.
        path: A folder, a zip or the address of a zip.
        task_id: The session to go on with; a new one if None.

    Returns:
        ``status`` (``valid`` or ``invalid``), ``workingDir``, ``sourceDir``, ``datasetDir``, ``taskId`` and ``error``.
    """
    task_id = task_id or sessions.new_task_id()
    session = sessions.session_dir(task_id)
    output_dir = session / "source"
    path = path.strip()
    kind = source_kind(path)
    source_type = SOURCE_TYPES[kind]
    shown = without_credentials(path)  # an address with a password is refused, and not kept either
    fetch = {
        "source_type": source_type, "params": {"url" if kind == "url" else "path": shown},
        "output_dir": str(output_dir), "input_dir": None,
    }

    def keep(status: str, error: str | None) -> None:
        """Writes how the attempt went in the session.

        Args:
            status: ``done`` or ``error``.
            error: Why.
        """
        sessions.write_fetch_phase(
            task_id, product_type=product_type, source_type=source_type, fetch=fetch, status=status, error=error,
        )

    answer: dict[str, Any] = {"workingDir": None, "sourceDir": shown, "datasetDir": None, "taskId": task_id}
    try:
        found = Path(path).expanduser() if kind == "folder" else folders.extract_source(path, session / "dataset")
        answer["datasetDir"] = str(found)
        working_dir = folders.create_working_copy(found, output_dir)
        fetch["input_dir"] = str(working_dir)
        keep("done", None)
        return {**answer, "status": "valid", "workingDir": str(working_dir), "error": None}
    except RuntimeError as exc:
        keep("error", str(exc))
        return {**answer, "status": "invalid", "error": str(exc)}
