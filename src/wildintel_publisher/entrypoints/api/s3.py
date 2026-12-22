"""FastAPI router — the S3-compatible remotes: listing and testing them, and uploading a package's public images to one,
which the wizard starts once the metadata step is applied."""
import logging
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.s3.infrastructure.api_schemas import (
    S3PublishArchiveRequest,
    S3TestConnectionRequest,
    S3UploadRequest,
)
from wildintel_publisher.modules.s3.domain.ports import S3Service
from wildintel_publisher.shared.answers import TaskAnswer
from wildintel_publisher.shared.errors import AlreadyPublished, InvalidProduct, InvalidRequest
from wildintel_publisher.modules.s3.infrastructure.api_schemas import (
    S3ArchiveAnswer,
    S3ConfigAnswer,
    S3ConnectionAnswer,
    S3UploadStatusAnswer,
)

router = APIRouter(prefix="/api/s3", tags=["s3"], route_class=DishkaSyncRoute)
logger = logging.getLogger(__name__)


@router.get("/config", response_model=S3ConfigAnswer, response_model_exclude_unset=True)
def get_config(s3: FromDishka[S3Service]) -> dict:
    """The saved remotes from settings.toml (no access/secret key values).\f

    Args:
        s3: The module.

    Returns:
        ``remotes``: see ``S3Service.list_remotes``.
    """
    return {"remotes": s3.list_remotes()}


@router.post("/test-connection", response_model=S3ConnectionAnswer, response_model_exclude_unset=True)
def test_connection(req: S3TestConnectionRequest, s3: FromDishka[S3Service]) -> dict:
    """Verify a S3 bucket/credentials combination. Nothing is saved — the settings page saves the remote itself.\f

    Args:
        req: What to try.
        s3: The module.

    Returns:
        See ``S3Service.test_connection``.

    Raises:
        HTTPException: 400 for what is missing or refused, 502 for anything else.
    """
    try:
        return s3.test_connection(
            remote_id=req.remote_id, access_key=req.access_key, secret_key=req.secret_key, bucket=req.bucket,
            endpoint_url=req.endpoint_url, region=req.region, verify_ssl=req.verify_ssl,
        )
    except ValueError as exc:
        logger.warning("S3 test-connection failed: %s", exc)
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        logger.warning("S3 test-connection failed with an unexpected error: %s", exc)
        raise HTTPException(502, f"Could not verify the S3 connection: {exc}") from exc


@router.post("/upload", response_model=TaskAnswer, response_model_exclude_unset=True)
def start_upload(req: S3UploadRequest, s3: FromDishka[S3Service]) -> dict:
    """Starts downloading every public image of the package in input_dir and uploading it to the saved remote remote_id,
    rewriting media.csv's filePath to the public URLs. Returns a task_id; poll GET /api/s3/upload/{task_id}. A missing
    bucket/credentials shows up there as an error status, not here.\f

    Args:
        req: The package and the remote.
        s3: The module.

    Returns:
        ``task_id``.

    Raises:
        HTTPException: 400 for an unknown remote, a remote without keys or a folder without media.csv.
    """
    try:
        connection = s3.remote_upload_config(req.remote_id, "images")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    media_dir = Path(req.media_dir) if req.media_dir else None
    try:
        task_id = s3.start_upload(
            input_dir=Path(req.input_dir), media_dir=media_dir, config={**connection, "dry_run": req.dry_run},
        )
    except InvalidRequest as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"task_id": task_id}


@router.get("/upload/{task_id}", response_model=S3UploadStatusAnswer, response_model_exclude_unset=True)
def upload_status(task_id: str, s3: FromDishka[S3Service]) -> dict:
    """Poll a S3 upload task — {"status": "running"|"done"|"error", "stage", "error", "downloaded_images", "uploaded",
    "total", "rewritten"}.\f

    Args:
        task_id: The task.
        s3: The module.

    Returns:
        See ``S3Service.upload_status``.

    Raises:
        HTTPException: 404 for an unknown task.
    """
    result = s3.upload_status(task_id)
    if result is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return result


@router.post("/publish-archive", response_model=S3ArchiveAnswer, response_model_exclude_unset=True)
def publish_archive(req: S3PublishArchiveRequest, s3: FromDishka[S3Service]) -> dict:
    """Builds the camtrapdp-remote.zip that GBIF reads from the package in input_dir and hosts it in the saved remote remote_id,
    which holds archives (not the images). Its address does not change and it is never overwritten.\f

    Args:
        req: The package and the remote.
        s3: The module.

    Returns:
        See ``S3Service.publish_archive``.

    Raises:
        HTTPException: 400 for an unknown remote, one of another kind, a remote without keys, a package GBIF would refuse or
            empty, or a missing name or version; 409 if that version is hosted already.
    """
    try:
        connection = s3.remote_upload_config(req.remote_id, "archives")
        return s3.publish_archive(input_dir=Path(req.input_dir), dry_run=req.dry_run, **connection)
    except AlreadyPublished as exc:
        raise HTTPException(409, str(exc)) from exc
    except (ValueError, InvalidProduct) as exc:
        raise HTTPException(400, str(exc)) from exc
