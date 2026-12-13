"""FastAPI router — B2SHARE (EUDAT) publishing.

No server-side session: every endpoint resolves the token fresh per call,
falling back to settings.toml (see B2ShareService)."""
import logging
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHService
from wildintel_publisher.modules.repositories.b2share.infrastructure.api_schemas import (
    B2ShareRecordsRequest,
    B2SharePublishRequest,
    B2ShareSyncPidRequest,
    B2ShareTestTokenRequest,
)
from wildintel_publisher.modules.repositories.b2share.domain.ports import B2ShareService
from wildintel_publisher.modules.repositories.b2share.domain.record import DEFAULT_VERSION
from wildintel_publisher.modules.products.domain.envelope import DEFAULT_IMAGE_TIMEOUT
from wildintel_publisher.modules.repositories.b2share.infrastructure.api_schemas import (
    B2ShareConfigAnswer,
    B2ShareSyncPidAnswer,
)
from wildintel_publisher.shared.errors import BadCredentials
from wildintel_publisher.shared.answers import (
    OkAnswer,
    PublishedItemAnswer,
    TaskAnswer,
    TaskStatusAnswer,
)

router = APIRouter(prefix="/api/b2share", tags=["b2share"], route_class=DishkaSyncRoute)
logger = logging.getLogger(__name__)


@router.get("/config", response_model=B2ShareConfigAnswer, response_model_exclude_unset=True)
def get_config(b2share: FromDishka[B2ShareService]) -> dict:
    """Current B2SHARE defaults from settings.toml (no token value).\f

    Args:
        b2share: The module.

    Returns:
        See ``B2ShareService.connection_defaults``.
    """
    return b2share.connection_defaults()


@router.post("/test-token", response_model=OkAnswer, response_model_exclude_unset=True)
def test_token(req: B2ShareTestTokenRequest, b2share: FromDishka[B2ShareService]) -> dict:
    """Verify a B2SHARE token, and save it (with environment, if given) to
    settings.toml once verified — so it doesn't need to be retyped.\f

    Args:
        req: The token.
        b2share: The module.

    Returns:
        ``ok``.

    Raises:
        HTTPException: 400 without a token, 401 if rejected, 502 for anything else.
    """
    try:
        token = b2share.resolve_token(req.token, req.environment)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    environment = req.environment or b2share.connection_defaults()["environment"]
    try:
        result = b2share.test_token(token, environment)
    except BadCredentials as exc:
        logger.warning("B2SHARE test-token failed: %s", exc)
        raise HTTPException(401, str(exc)) from exc
    except Exception as exc:
        logger.warning("B2SHARE test-token failed with an unexpected error: %s", exc)
        raise HTTPException(502, f"Could not verify the B2SHARE token: {exc}") from exc

    b2share.save_config(req.environment, None, req.token)
    return result


@router.post("/publish", response_model=TaskAnswer, response_model_exclude_unset=True)
async def publish(req: B2SharePublishRequest, b2share: FromDishka[B2ShareService]) -> dict:
    """Start prepare -> upload -> release as a background task.
    Returns a task_id; poll GET /api/b2share/publish/{task_id} for status.\f

    Args:
        req: The publication.
        b2share: The module.

    Returns:
        ``task_id``.

    Raises:
        HTTPException: 400 without a token or a community, or in link mode without a dataset.
    """
    try:
        token = b2share.resolve_token(req.token, req.environment)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    if not req.mirror_images and not req.hfh_repo_id:
        raise HTTPException(400, "Link mode needs a HuggingFace Hub repository to link media.csv to.")

    defaults = b2share.connection_defaults()
    environment = req.environment or defaults["environment"]
    community_id = req.community_id or defaults["community_id_by_environment"][environment]
    if not community_id:
        raise HTTPException(400, "Missing the EUDAT B2SHARE community UUID.")

    b2share.save_config(req.environment, req.community_id, req.token)

    task_id = b2share.start_publish(
        input_dir=Path(req.input_dir),
        output_dir=Path(req.output_dir) if req.output_dir else None,
        version=req.version or DEFAULT_VERSION,
        timeout=req.timeout or DEFAULT_IMAGE_TIMEOUT,
        mirror_images=req.mirror_images,
        hfh_repo_id=req.hfh_repo_id,
        environment=environment,
        community_id=community_id,
        token=token,
        output_mode=req.output_mode,
    )
    return {"task_id": task_id}


@router.get("/publish/{task_id}", response_model=TaskStatusAnswer, response_model_exclude_unset=True)
def publish_status(task_id: str, b2share: FromDishka[B2ShareService]) -> dict:
    """Poll the status of a B2SHARE publish task.\f

    Args:
        task_id: The task.
        b2share: The module.

    Returns:
        See ``B2ShareService.publish_status``.

    Raises:
        HTTPException: 404 for an unknown task.
    """
    status = b2share.publish_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status


@router.post("/records", response_model=list[PublishedItemAnswer], response_model_exclude_unset=True)
def records(req: B2ShareRecordsRequest, b2share: FromDishka[B2ShareService]) -> list[dict]:
    """Published records belonging to the caller's own token, on
    req.environment (sandbox/production) — B2SharePublishForm's own
    "Search existing records" button, so the user can pick an
    existing_record_id from a list instead of typing/tracking one by hand.\f

    Args:
        req: The search.
        b2share: The module.

    Returns:
        The records.

    Raises:
        HTTPException: 400 without a token or if they cannot be listed.
    """
    try:
        token = b2share.resolve_token(req.token, req.environment)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    try:
        return b2share.search_records(req.environment, token, req.query)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/sync-pid", response_model=B2ShareSyncPidAnswer, response_model_exclude_unset=True)
def sync_pid(req: B2ShareSyncPidRequest, b2share: FromDishka[B2ShareService], hfh: FromDishka[HFHService]) -> dict:
    """Reflects the already-available B2SHARE PID/DOI in the HFH export's
    CITATION.cff, and re-uploads it (plus checksums-sha256.txt) to the
    given HuggingFace Hub repo.\f

    Args:
        req: The record and the dataset.
        b2share: The module.
        hfh: Hugging Face Hub, for its token.

    Returns:
        ``pid`` and ``repo_url``.

    Raises:
        HTTPException: 400 without a token or if it cannot be synced.
    """
    try:
        hfh_token = hfh.resolve_token(req.hfh_token)
        token = b2share.resolve_token(req.token, req.environment)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    try:
        return b2share.publish_pid_to_hfh(
            environment=req.environment, record_id=req.record_id, token=token,
            hfh_repo_id=req.hfh_repo_id,
            hfh_token=hfh_token,
        )
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc

