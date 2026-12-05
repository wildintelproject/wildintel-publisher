"""Writing a file so that it is never left half written."""
from __future__ import annotations

import uuid
from pathlib import Path


def write_text(path: Path, text: str) -> None:
    """Writes `text` to `path` in one step: whoever reads it sees what it held before or all of the new text.

    The temporary file has a name of its own, so two writing at once do not take each other's.

    Args:
        path: The file; its folder must exist.
        text: What it will hold, in UTF-8.
    """
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
