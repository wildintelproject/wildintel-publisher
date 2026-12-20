"""FastAPI router — local filesystem browsing, for the directory picker used
by the "Local Directory" Camtrap DP source."""
import logging

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.files.domain.ports import FilesService, NativeDialogUnavailable
from wildintel_publisher.entrypoints.api.api_schemas import (
    BrowseAnswer,
    OpenDirectoryAnswer,
    OpenDirectoryRequest,
    PickDirectoryAnswer,
    PickDirectoryRequest,
)

router = APIRouter(prefix="/api/fs", tags=["fs"], route_class=DishkaSyncRoute)
logger = logging.getLogger(__name__)


@router.get("/browse", response_model=BrowseAnswer, response_model_exclude_unset=True)
def browse(files: FromDishka[FilesService], path: str = "", zips: bool = False, ndjson: bool = False) -> dict:
    """The folders inside a path, for the folder picker.

    A path that is no longer there is corrected to the nearest one that is, or to the home folder.

    \f

    Args:
        files: The folders and dialogs.
        path: Where to look.
        zips: Whether the zip files are listed too.
        ndjson: Whether the NDJSON files are listed with them.

    Returns:
        The folders.

    Raises:
        HTTPException: 403, permission denied.
    """
    try:
        return files.browse(path, zips=zips, ndjson=ndjson)
    except PermissionError as exc:
        logger.warning("Permission denied browsing %s", path)
        raise HTTPException(403, "Permission denied.") from exc


@router.post("/pick-directory", response_model=PickDirectoryAnswer, response_model_exclude_unset=True)
def pick_directory(req: PickDirectoryRequest, files: FromDishka[FilesService]) -> dict:
    """Opens the folder dialog of the operating system.

    \f

    Args:
        files: The folders and dialogs.
        req: The request.

    Returns:
        The folder chosen, or null if cancelled.

    Raises:
        HTTPException: 501, there is no dialog here; the page then browses on its own.
    """
    try:
        path = files.pick_directory(req.initial_path, req.title or "Select the directory")
    except NativeDialogUnavailable as exc:
        raise HTTPException(501, f"No native folder dialog available: {exc}") from exc
    return {"path": path}


@router.post("/pick-zip", response_model=PickDirectoryAnswer, response_model_exclude_unset=True)
def pick_zip(req: PickDirectoryRequest, files: FromDishka[FilesService]) -> dict:
    """Opens the file dialog of the operating system for a zip.

    \f

    Args:
        files: The folders and dialogs.
        req: The request.

    Returns:
        The file chosen, or null if cancelled.

    Raises:
        HTTPException: 501, there is no dialog here; the page then browses on its own.
    """
    try:
        path = files.pick_zip(req.initial_path, req.title or "Select the zip file", ndjson=req.ndjson)
    except NativeDialogUnavailable as exc:
        raise HTTPException(501, f"No native file dialog available: {exc}") from exc
    return {"path": path}


@router.post("/open-directory", response_model=OpenDirectoryAnswer, response_model_exclude_unset=True)
def open_directory(req: OpenDirectoryRequest, files: FromDishka[FilesService]) -> dict:
    """Shows a folder in the file manager of this machine.

    \f

    Args:
        files: The folders and dialogs.
        req: The request.

    Returns:
        ``opened``.

    Raises:
        HTTPException: 404, it is not a folder; 501, it cannot be opened here.
    """
    try:
        opened = files.open_directory(req.path)
    except NativeDialogUnavailable as exc:
        raise HTTPException(501, f"No file manager available: {exc}") from exc
    if not opened:
        raise HTTPException(404, f"{req.path!r} is not a folder.")
    return {"opened": True}
