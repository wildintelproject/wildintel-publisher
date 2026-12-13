"""FastAPI router — backups of the settings and of the record of publications."""
from typing import Annotated

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, Body, HTTPException
from fastapi.responses import Response

from wildintel_publisher.modules.backup.domain.archive import BackupError
from wildintel_publisher.modules.backup.domain.ports import BackupService
from wildintel_publisher.modules.backup.infrastructure.api_schemas import BackupContentsAnswer, RestorationAnswer

router = APIRouter(prefix="/api/backup", tags=["backup"], route_class=DishkaSyncRoute)

# The backup itself, as the body of the request.
ZipBody = Annotated[bytes, Body(media_type="application/zip")]


@router.get("/download", response_class=Response, responses={200: {"content": {"application/zip": {}}}})
def download(backups: FromDishka[BackupService], reports: bool = False) -> Response:
    """A backup of the configs and the record of publications, to download.

    \f

    Args:
        backups: The backups.
        reports: Whether the reports go too.

    Returns:
        The zip file.
    """
    name, data = backups.create(reports=reports)
    return Response(data, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/read", response_model=BackupContentsAnswer, response_model_exclude_unset=True)
def read(data: ZipBody, backups: FromDishka[BackupService]) -> dict:
    """What a backup holds and what of it is already here.

    \f

    Args:
        data: The file.
        backups: The backups.

    Returns:
        Its contents.

    Raises:
        HTTPException: 422 if it cannot be restored.
    """
    try:
        return backups.read(data)
    except BackupError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/restore", response_model=RestorationAnswer, response_model_exclude_unset=True)
def restore(data: ZipBody, backups: FromDishka[BackupService], replace: bool = False) -> dict:
    """Adds what a backup holds and is not here.

    \f

    Args:
        data: The file.
        backups: The backups.
        replace: Whether what is here is replaced too.

    Returns:
        What was done.

    Raises:
        HTTPException: 422 if it cannot be restored.
    """
    try:
        return backups.restore(data, replace=replace)
    except BackupError as exc:
        raise HTTPException(422, str(exc)) from exc
