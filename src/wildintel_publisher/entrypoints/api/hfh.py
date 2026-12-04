"""FastAPI router — HuggingFace Hub publishing.

No server-side session: every endpoint resolves the token fresh per call,
falling back to settings.toml (see HFHService)."""
from __future__ import annotations

import logging
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException
from huggingface_hub.errors import HfHubHTTPError

from wildintel_publisher.entrypoints import config, wiring
from wildintel_publisher.entrypoints.api.requests import HFHPublishRequest, HFHTestTokenRequest
from wildintel_publisher.modules.hfh.domain.ports import HFHService
from wildintel_publisher.modules.hfh.domain.repository import DEFAULT_VERSION
from wildintel_publisher.modules.products.domain.envelope import DEFAULT_IMAGE_TIMEOUT

router = APIRouter(prefix="/api/hfh", tags=["hfh"])
sync_router = APIRouter(route_class=DishkaSyncRoute)
logger = logging.getLogger(__name__)


@sync_router.get("/config")
def get_config(hfh: FromDishka[HFHService]) -> dict:
    """Current HFH defaults from settings.toml (no token value)."""
    return hfh.connection_defaults()


@sync_router.get("/datasets")
def my_datasets(hfh: FromDishka[HFHService]) -> list[dict]:
    """The saved token's own datasets (its user's and its organizations')
    — for the wizard's "new version" picker."""
    try:
        token = hfh.resolve_token(None)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    try:
        return hfh.list_my_datasets(token)
    except HfHubHTTPError as exc:
        raise HTTPException(401, "Incorrect or expired HuggingFace Hub token.") from exc


@sync_router.get("/repo-exists")
def repo_exists(repo_id: str, hfh: FromDishka[HFHService]) -> dict:
    """Whether a Hugging Face Hub dataset already exists — for the wizard
    to warn when a "new dataset" would actually publish on top of an
    existing one. Uses the saved token when there is one, so the user's own
    private datasets count too."""
    try:
        token = hfh.resolve_token(None)
    except ValueError:
        token = None
    return {"exists": hfh.repo_exists(repo_id, token)}


@sync_router.post("/test-token")
def test_token(req: HFHTestTokenRequest, hfh: FromDishka[HFHService]) -> dict:
    """Verify a HuggingFace Hub token, and save it (with repo_id, if given)
    to settings.toml once verified — so it doesn't need to be retyped."""
    try:
        token = hfh.resolve_token(req.token)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    try:
        result = hfh.test_token(token, req.repo_id, req.version)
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


@router.post("/publish")
async def publish(req: HFHPublishRequest) -> dict:
    """Start prepare -> upload -> release as a background task.
    Returns a task_id; poll GET /api/hfh/publish/{task_id} for status."""
    hfh = wiring.build_hfh()
    try:
        token = hfh.resolve_token(req.token)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    if not req.repo_id:
        raise HTTPException(400, "Missing the HuggingFace Hub repository (user_or_org/dataset).")

    hfh.save_config(req.repo_id, req.token)

    output_dir = Path(req.output_dir) if req.output_dir else config.get_hfh_output_dir()
    task_id = hfh.start_publish(
        input_dir=Path(req.input_dir),
        output_dir=output_dir,
        version=req.version or DEFAULT_VERSION,
        timeout=req.timeout or DEFAULT_IMAGE_TIMEOUT,
        repo_id=req.repo_id,
        private=req.private,
        token=token,
        mirror_images=req.mirror_images,
        output_mode=req.output_mode,
    )
    return {"task_id": task_id}


@sync_router.get("/publish/{task_id}")
def publish_status(task_id: str, hfh: FromDishka[HFHService]) -> dict:
    """Poll the status of a HuggingFace Hub publish task."""
    status = hfh.publish_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status


router.include_router(sync_router)
