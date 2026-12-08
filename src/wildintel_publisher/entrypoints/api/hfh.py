"""FastAPI router — HuggingFace Hub publishing.

No server-side session: every endpoint resolves the token fresh per call,
falling back to settings.toml (see HFHService)."""
import logging
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException
from huggingface_hub.errors import HfHubHTTPError

from wildintel_publisher.modules.repositories.hfh.infrastructure.api_schemas import (
    HFHPublishRequest,
    HFHTestTokenRequest,
)
from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHService
from wildintel_publisher.modules.repositories.hfh.domain.repository import DEFAULT_VERSION
from wildintel_publisher.modules.products.domain.envelope import DEFAULT_IMAGE_TIMEOUT
from wildintel_publisher.modules.repositories.hfh.infrastructure.api_schemas import (
    HFHConfigAnswer,
    HFHRepoExistsAnswer,
    HFHTokenAnswer,
)
from wildintel_publisher.shared.answers import (
    PublishedItemAnswer,
    TaskAnswer,
    TaskStatusAnswer,
)

router = APIRouter(prefix="/api/hfh", tags=["hfh"], route_class=DishkaSyncRoute)
logger = logging.getLogger(__name__)


@router.get("/config", response_model=HFHConfigAnswer, response_model_exclude_unset=True)
def get_config(hfh: FromDishka[HFHService]) -> dict:
    """Current HFH defaults from settings.toml (no token value).\f

    Args:
        hfh: The module.

    Returns:
        See ``HFHService.connection_defaults``.
    """
    return hfh.connection_defaults()


@router.get("/datasets", response_model=list[PublishedItemAnswer], response_model_exclude_unset=True)
def my_datasets(hfh: FromDishka[HFHService], product_type: str | None = None) -> list[dict]:
    """The saved token's own datasets (its user's and its organizations')
    — for the wizard's "new version" picker.\f

    Args:
        hfh: The module.
        product_type: The type being published: an AI model lists the models.

    Returns:
        See ``HFHService.list_my_datasets``.

    Raises:
        HTTPException: 400 without a token, 401 if it is refused.
    """
    try:
        token = hfh.resolve_token(None)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    try:
        return hfh.list_my_datasets(token, product_type)
    except HfHubHTTPError as exc:
        raise HTTPException(401, "Incorrect or expired HuggingFace Hub token.") from exc


@router.get("/repo-exists", response_model=HFHRepoExistsAnswer, response_model_exclude_unset=True)
def repo_exists(repo_id: str, hfh: FromDishka[HFHService], product_type: str | None = None) -> dict:
    """Whether a Hugging Face Hub dataset already exists — for the wizard
    to warn when a "new dataset" would actually publish on top of an
    existing one. Uses the saved token when there is one, so the user's own
    private datasets count too.\f

    Args:
        repo_id: ``user_or_organization/dataset``.
        hfh: The module.
        product_type: The type being published: an AI model looks among the models.

    Returns:
        ``exists``.
    """
    try:
        token = hfh.resolve_token(None)
    except ValueError:
        token = None
    return {"exists": hfh.repo_exists(repo_id, token, product_type)}


@router.post("/test-token", response_model=HFHTokenAnswer, response_model_exclude_unset=True)
def test_token(req: HFHTestTokenRequest, hfh: FromDishka[HFHService]) -> dict:
    """Verify a HuggingFace Hub token, and save it (with repo_id, if given)
    to settings.toml once verified — so it doesn't need to be retyped.\f

    Args:
        req: The token.
        hfh: The module.

    Returns:
        See ``HFHService.test_token``.

    Raises:
        HTTPException: 400 without a token, 401 if it is refused, 502 if the Hub fails.
    """
    try:
        token = hfh.resolve_token(req.token)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    try:
        result = hfh.test_token(token, req.repo_id, req.version, req.product_type)
    except HfHubHTTPError as exc:
        status_code = exc.response.status_code if exc.response is not None else None
        if status_code in (401, 403):
            logger.warning("HFH test-token failed: %s", exc)
            raise HTTPException(401, "Incorrect or expired HuggingFace Hub token.") from exc
        logger.warning("HFH test-token failed with an unexpected Hugging Face Hub error: %s", exc)
        raise HTTPException(502, f"Hugging Face Hub returned an unexpected error: {exc}") from exc
    except Exception as exc:
        logger.warning("HFH test-token failed: %s", exc)
        raise HTTPException(502, f"Could not reach Hugging Face Hub: {exc}") from exc

    hfh.save_config(req.repo_id, req.token)
    return result


@router.post("/publish", response_model=TaskAnswer, response_model_exclude_unset=True)
async def publish(req: HFHPublishRequest, hfh: FromDishka[HFHService]) -> dict:
    """Start prepare -> upload -> release as a background task.
    Returns a task_id; poll GET /api/hfh/publish/{task_id} for status.\f

    Args:
        req: The publication.
        hfh: The module.

    Returns:
        ``task_id``.

    Raises:
        HTTPException: 400 without a token or a repository.
    """
    try:
        token = hfh.resolve_token(req.token)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    if not req.repo_id:
        raise HTTPException(400, "Missing the HuggingFace Hub repository (user_or_org/dataset).")

    hfh.save_config(req.repo_id, req.token)

    task_id = hfh.start_publish(
        input_dir=Path(req.input_dir),
        output_dir=Path(req.output_dir) if req.output_dir else None,
        version=req.version or DEFAULT_VERSION,
        timeout=req.timeout or DEFAULT_IMAGE_TIMEOUT,
        repo_id=req.repo_id,
        private=req.private,
        token=token,
        mirror_images=req.mirror_images,
        output_mode=req.output_mode,
    )
    return {"task_id": task_id}


@router.get("/publish/{task_id}", response_model=TaskStatusAnswer, response_model_exclude_unset=True)
def publish_status(task_id: str, hfh: FromDishka[HFHService]) -> dict:
    """Poll the status of a HuggingFace Hub publish task.\f

    Args:
        task_id: The task.
        hfh: The module.

    Returns:
        See ``HFHService.publish_status``.

    Raises:
        HTTPException: 404 for an unknown task.
    """
    status = hfh.publish_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status

