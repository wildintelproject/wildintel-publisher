"""The folders of this computer, for the directory picker of the web app: the backend runs where its browser does."""
from __future__ import annotations

from pathlib import Path
from typing import Any


def existing_folder(path: str) -> Path | None:
    """The folder `path` names, `~` expanded.

    Args:
        path: What the user typed or chose.

    Returns:
        The folder, or None if there is no folder there.
    """
    folder = Path(path).expanduser()
    return folder if folder.is_dir() else None


def browse(path: str = "") -> dict[str, Any]:
    """The subfolders of a folder, hidden ones left out.

    A path that is empty or is not a folder is corrected to its nearest ancestor that is one, or to the home folder, so
    that the picker never fails on a stale starting point.

    Args:
        path: The folder to list.

    Returns:
        {"current", "parent" (None at the root), "dirs": [{"name", "path"}]}.

    Raises:
        PermissionError: the folder cannot be listed.
    """
    p = Path(path).resolve() if path else Path.home()
    while not p.is_dir():
        if p.parent == p:
            p = Path.home()
            break
        p = p.parent
    dirs = sorted(
        (item for item in p.iterdir() if item.is_dir() and not item.name.startswith(".")),
        key=lambda x: x.name.lower(),
    )
    return {
        "current": str(p),
        "parent": str(p.parent) if p.parent != p else None,
        "dirs": [{"name": d.name, "path": str(d)} for d in dirs],
    }
