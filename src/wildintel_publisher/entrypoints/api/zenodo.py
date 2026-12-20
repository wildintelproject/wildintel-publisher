"""FastAPI router — Zenodo publishing.

No server-side session: every endpoint resolves the token fresh per call,
falling back to settings.toml (see ZenodoService)."""
import logging
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHService
from wildintel_publisher.modules.repositories.zenodo.infrastructure.api_schemas import (
    ZenodoDepositionsRequest,
    ZenodoPublishRequest,
    ZenodoSyncDoiRequest,
    ZenodoTestTokenRequest,
)
from wildintel_publisher.modules.products.domain.envelope import DEFAULT_IMAGE_TIMEOUT
from wildintel_publisher.modules.repositories.zenodo.domain.deposit import DEFAULT_VERSION
from wildintel_publisher.modules.repositories.zenodo.domain.ports import ZenodoService
from wildintel_publisher.modules.repositories.zenodo.infrastructure.api_schemas import (
    ZenodoConfigAnswer,
    ZenodoSyncDoiAnswer,
)
from wildintel_publisher.shared.errors import BadCredentials
from wildintel_publisher.shared.answers import (
    OkAnswer,
    PublishedItemAnswer,
    TaskAnswer,
    TaskStatusAnswer,
)

router = APIRouter(prefix="/api/zenodo", tags=["zenodo"], route_class=DishkaSyncRoute)
logger = logging.getLogger(__name__)


@router.get("/config", response_model=ZenodoConfigAnswer, response_model_exclude_unset=True)
def get_config(zenodo: FromDishka[ZenodoService]) -> dict:
    """Current ZENODO defaults from settings.toml (no token value).\f

    Args:
        zenodo: The module.

    Returns:
        See ``ZenodoService.connection_defaults``.
    """
    return zenodo.connection_defaults()


@router.post("/test-token", response_model=OkAnswer, response_model_exclude_unset=True)
def test_token(req: ZenodoTestTokenRequest, zenodo: FromDishka[ZenodoService]) -> dict:
    """Verify a Zenodo token, and save it (with environment, if given) to
    settings.toml once verified — so it doesn't need to be retyped.\f

    Args:
        req: The token.
        zenodo: The module.

    Returns:
        ``ok``.

    Raises:
        HTTPException: 400 without a token, 401 if rejected, 502 for anything else.
    """
    try:
        token = zenodo.resolve_token(req.token, req.environment)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    environment = req.environment or zenodo.connection_defaults()["environment"]
    try:
        result = zenodo.test_token(token, environment)
    except BadCredentials as exc:
        logger.warning("Zenodo test-token failed: %s", exc)
        raise HTTPException(401, str(exc)) from exc
    except Exception as exc:
        logger.warning("Zenodo test-token failed with an unexpected error: %s", exc)
        raise HTTPException(502, f"Could not verify the Zenodo token: {exc}") from exc

    zenodo.save_config(req.environment, None, req.token)
    return result


@router.post("/publish", response_model=TaskAnswer, response_model_exclude_unset=True)
async def publish(req: ZenodoPublishRequest, zenodo: FromDishka[ZenodoService]) -> dict:
    """Start prepare -> upload -> release as a background task.
    Returns a task_id; poll GET /api/zenodo/publish/{task_id} for status.\f

    Args:
        req: The publication.
        zenodo: The module.

    Returns:
        ``task_id``.

    Raises:
        HTTPException: 400 without a token, or in link mode without a dataset.
    """
    try:
        token = zenodo.resolve_token(req.token, req.environment)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    if not req.mirror_images and not req.hfh_repo_id:
        raise HTTPException(400, "Link mode needs a HuggingFace Hub repository to link media.csv to.")

    defaults = zenodo.connection_defaults()
    environment = req.environment or defaults["environment"]
    communities = req.communities if req.communities is not None else defaults["communities_by_environment"][environment]

    zenodo.save_config(req.environment, req.communities, req.token)

    task_id = zenodo.start_publish(
        input_dir=Path(req.input_dir),
        output_dir=Path(req.output_dir) if req.output_dir else None,
        version=req.version or DEFAULT_VERSION,
        timeout=req.timeout or DEFAULT_IMAGE_TIMEOUT,
        mirror_images=req.mirror_images,
        hfh_repo_id=req.hfh_repo_id,
        environment=environment,
        communities=communities,
        token=token,
        output_mode=req.output_mode,
    )
    return {"task_id": task_id}


@router.get("/publish/{task_id}", response_model=TaskStatusAnswer, response_model_exclude_unset=True)
def publish_status(task_id: str, zenodo: FromDishka[ZenodoService]) -> dict:
    """Poll the status of a Zenodo publish task.\f

    Args:
        task_id: The task.
        zenodo: The module.

    Returns:
        See ``ZenodoService.publish_status``.

    Raises:
        HTTPException: 404 for an unknown task.
    """
    status = zenodo.publish_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status


@router.post("/depositions", response_model=list[PublishedItemAnswer], response_model_exclude_unset=True)
def depositions(req: ZenodoDepositionsRequest, zenodo: FromDishka[ZenodoService]) -> list[dict]:
    """Published depositions belonging to the caller's own token, on
    req.environment (sandbox/production) — ZenodoPublishForm's own "Search
    existing depositions" button, so the user can pick an
    existing_deposition_id from a list instead of typing/tracking a numeric
    id by hand.\f

    Args:
        req: The search.
        zenodo: The module.

    Returns:
        The depositions.

    Raises:
        HTTPException: 400 without a token or if they cannot be listed.
    """
    try:
        token = zenodo.resolve_token(req.token, req.environment)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    try:
        return zenodo.search_depositions(req.environment, token, req.query)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/sync-doi", response_model=ZenodoSyncDoiAnswer, response_model_exclude_unset=True)
def sync_doi(req: ZenodoSyncDoiRequest, zenodo: FromDishka[ZenodoService], hfh: FromDishka[HFHService]) -> dict:
    """Reflects the already-published Zenodo DOI in the HFH export's
    CITATION.cff, and re-uploads it (plus checksums-sha256.txt) to the
    given HuggingFace Hub repo.\f

    Args:
        req: The deposition and the dataset.
        zenodo: The module.
        hfh: Hugging Face Hub, for its token.

    Returns:
        ``doi`` and ``repo_url``.

    Raises:
        HTTPException: 400 without a token or if it cannot be synced.
    """
    try:
        hfh_token = hfh.resolve_token(req.hfh_token)
        token = zenodo.resolve_token(req.token, req.environment)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    try:
        return zenodo.publish_doi_to_hfh(
            environment=req.environment, deposition_id=req.deposition_id, token=token,
            hfh_repo_id=req.hfh_repo_id,
            hfh_token=hfh_token,
        )
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc

