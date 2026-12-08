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
def browse(path: str = "", zips: bool = False) -> dict:
    """The folders inside a path, for the folder picker.

    A path that is no longer there is corrected to the nearest one that is, or to the home folder.

    \f

    Args:
        path: Where to look.
        zips: Whether the zip files are listed too.

    Returns:
        The folders.

    Raises:
        HTTPException: 403, permission denied.
    """
    try:
        return folder_browser.browse(path, zips=zips)
    except PermissionError as exc:
        logger.warning("Permission denied browsing %s", path)
        raise HTTPException(403, "Permission denied.") from exc


@router.post("/pick-directory", response_model=PickDirectoryAnswer, response_model_exclude_unset=True)
def pick_directory(req: PickDirectoryRequest) -> dict:
    """Opens the folder dialog of the operating system.

    \f

    Args:
        req: The request.

    Returns:
        The folder chosen, or null if cancelled.

    Raises:
        HTTPException: 501, there is no dialog here; the page then browses on its own.
    """
    try:
        path = native_dialog.pick_directory(req.initial_path, req.title or "Select the directory")
    except native_dialog.NativeDialogUnavailable as exc:
        raise HTTPException(501, f"No native folder dialog available: {exc}") from exc
    return {"path": path}


@router.post("/pick-zip", response_model=PickDirectoryAnswer, response_model_exclude_unset=True)
def pick_zip(req: PickDirectoryRequest) -> dict:
    """Opens the file dialog of the operating system for a zip.

    \f

    Args:
        req: The request.

    Returns:
        The file chosen, or null if cancelled.

    Raises:
        HTTPException: 501, there is no dialog here; the page then browses on its own.
    """
    try:
        path = native_dialog.pick_zip(req.initial_path, req.title or "Select the zip file")
    except native_dialog.NativeDialogUnavailable as exc:
        raise HTTPException(501, f"No native file dialog available: {exc}") from exc
    return {"path": path}


@router.post("/open-directory", response_model=OpenDirectoryAnswer, response_model_exclude_unset=True)
def open_directory(req: OpenDirectoryRequest) -> dict:
    """Shows a folder in the file manager of this machine.

    \f

    Args:
        req: The request.

    Returns:
        ``opened``.

    Raises:
        HTTPException: 404, it is not a folder; 501, it cannot be opened here.
    """
    folder = folder_browser.existing_folder(req.path)
    if folder is None:
        raise HTTPException(404, f"{req.path!r} is not a folder.")
    try:
        native_dialog.open_directory(str(folder))
    except native_dialog.NativeDialogUnavailable as exc:
        raise HTTPException(501, f"No file manager available: {exc}") from exc
    return {"opened": True}
