"""FastAPI router — local filesystem browsing, for the directory picker used
by the "Local Directory" Camtrap DP source."""
import logging

from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    OpenDirectoryRequest,
    PickDirectoryRequest,
)
from wildintel_publisher.shared import folder_browser, native_dialog
from wildintel_publisher.entrypoints.api.api_schemas import (
    BrowseAnswer,
    OpenDirectoryAnswer,
    PickDirectoryAnswer,
)

router = APIRouter(prefix="/api/fs", tags=["fs"])
logger = logging.getLogger(__name__)


@router.get("/browse", response_model=BrowseAnswer, response_model_exclude_unset=True)
def browse(path: str = "") -> dict:
    """Subdirectories of `path`, for the directory picker.

    No `path` (or one that doesn't exist / isn't a directory) walks up to
    the nearest valid ancestor, falling back to the user's home directory —
    the picker never errors out on a stale starting path, it just corrects
    to somewhere sensible.
    """
    try:
        return folder_browser.browse(path)
    except PermissionError as exc:
        logger.warning("Permission denied browsing %s", path)
        raise HTTPException(403, "Permission denied.") from exc


@router.post("/pick-directory", response_model=PickDirectoryAnswer, response_model_exclude_unset=True)
def pick_directory(req: PickDirectoryRequest) -> dict:
    """Opens the operating system's own folder dialog (see
    services.native_dialog) and returns the chosen path — {"path": null}
    when the user cancels. 501 when this machine can't open one, so the
    frontend falls back to its in-page browser."""
    try:
        path = native_dialog.pick_directory(req.initial_path, req.title or "Select the directory")
    except native_dialog.NativeDialogUnavailable as exc:
        raise HTTPException(501, f"No native folder dialog available: {exc}") from exc
    return {"path": path}


@router.post("/open-directory", response_model=OpenDirectoryAnswer, response_model_exclude_unset=True)
def open_directory(req: OpenDirectoryRequest) -> dict:
    """Shows a folder in this machine's file manager. 404 if it isn't a folder; 501 when there is no way to open one here."""
    folder = folder_browser.existing_folder(req.path)
    if folder is None:
        raise HTTPException(404, f"{req.path!r} is not a folder.")
    try:
        native_dialog.open_directory(str(folder))
    except native_dialog.NativeDialogUnavailable as exc:
        raise HTTPException(501, f"No file manager available: {exc}") from exc
    return {"opened": True}
