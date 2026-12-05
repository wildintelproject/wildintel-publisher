"""FastAPI router — Trapper integration.

No server-side session: every endpoint resolves credentials fresh per call
(request body, falling back to settings.toml — see TrapperService).
"""
import logging

import httpx
from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException
from trapper_client import err

from wildintel_publisher.modules.sources.infrastructure.api_schemas import (
    ClassificationProjectsRequest,
    DeploymentsRequest,
    DownloadRequest,
    TrapperCredentials,
)
from wildintel_publisher.modules.sources.domain.ports import TrapperService
from wildintel_publisher.modules.sources.infrastructure.api_schemas import (
    ClassificationProjectsAnswer,
    DeploymentsAnswer,
    ResearchProjectsAnswer,
    TrapperConfigAnswer,
    TrapperConnectionAnswer,
)
from wildintel_publisher.shared.answers import (
    FetchStatusAnswer,
    TaskAnswer,
)

router = APIRouter(prefix="/api/trapper", tags=["trapper"], route_class=DishkaSyncRoute)
logger = logging.getLogger(__name__)


def _http_exc(exc: Exception) -> HTTPException:
    if isinstance(exc, err.UnauthorizedError):
        return HTTPException(401, "Incorrect Trapper username or password.")
    if isinstance(exc, err.ForbiddenError):
        return HTTPException(403, "You don't have permission to access this Trapper resource.")
    if isinstance(exc, err.NotFoundError):
        return HTTPException(404, "Trapper resource not found.")
    if isinstance(exc, err.APIError):
        return HTTPException(400, str(exc))
    if isinstance(exc, httpx.ConnectError):
        return HTTPException(502, f"Could not connect to the Trapper server: {exc}")
    if isinstance(exc, httpx.TimeoutException):
        return HTTPException(504, f"Timed out connecting to the Trapper server: {exc}")
    return HTTPException(400, str(exc))


def _resolve(trapper: TrapperService, req: TrapperCredentials) -> tuple[str, str, str]:
    try:
        return trapper.resolve_credentials(req.url, req.username, req.password)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/config", response_model=TrapperConfigAnswer, response_model_exclude_unset=True)
def get_config(trapper: FromDishka[TrapperService]) -> dict:
    """Current TRAPPER connection defaults from settings.toml (no password value)."""
    return trapper.connection_defaults()


@router.post("/test-connection", response_model=TrapperConnectionAnswer, response_model_exclude_unset=True)
def test_connection(req: TrapperCredentials, trapper: FromDishka[TrapperService]) -> dict:
    """Verify Trapper credentials (without selecting any project yet), and
    save them to settings.toml once verified — so they don't need to be
    retyped next time."""
    url, username, password = _resolve(trapper, req)
    logger.info("Trapper test-connection: url=%s user=%s", url, username)
    try:
        result = trapper.test_connection(url, username, password)
    except Exception as exc:
        logger.warning("Trapper test-connection failed: %s", exc)
        raise _http_exc(exc) from exc
    trapper.save_credentials(url, username, password)
    return result


@router.post("/research-projects", response_model=ResearchProjectsAnswer, response_model_exclude_unset=True)
def research_projects(req: TrapperCredentials, trapper: FromDishka[TrapperService]) -> dict:
    """List research projects accessible to the given Trapper user."""
    url, username, password = _resolve(trapper, req)
    try:
        return {"results": trapper.list_research_projects(url, username, password)}
    except Exception as exc:
        raise _http_exc(exc) from exc


@router.post("/classification-projects", response_model=ClassificationProjectsAnswer, response_model_exclude_unset=True)
def classification_projects(req: ClassificationProjectsRequest, trapper: FromDishka[TrapperService]) -> dict:
    """List classification projects belonging to a research project."""
    url, username, password = _resolve(trapper, req)
    try:
        return {"results": trapper.list_classification_projects(
            url, username, password, req.research_project_pk,
        )}
    except Exception as exc:
        raise _http_exc(exc) from exc


@router.post("/deployments", response_model=DeploymentsAnswer, response_model_exclude_unset=True)
def deployments(req: DeploymentsRequest, trapper: FromDishka[TrapperService]) -> dict:
    """List deployments belonging to a classification project."""
    url, username, password = _resolve(trapper, req)
    try:
        return {"results": trapper.list_deployments(
            url, username, password, req.classification_project_pk,
        )}
    except Exception as exc:
        raise _http_exc(exc) from exc


@router.post("/download", response_model=TaskAnswer, response_model_exclude_unset=True)
async def download(req: DownloadRequest, trapper: FromDishka[TrapperService]) -> dict:
    """Start fetching the Camtrap DP package as a background task.
    Returns a task_id; poll GET /api/trapper/download/{task_id} for status."""
    url, username, password = _resolve(trapper, req)
    logger.info(
        "Trapper download requested: project_id=%d deployment_id=%s clear_cache=%s include_events=%s",
        req.project_id, req.deployment_id, req.clear_cache, req.include_events,
    )
    task_id = trapper.start_download(
        url=url, username=username, password=password,
        project_id=req.project_id, deployment_id=req.deployment_id, clear_cache=req.clear_cache,
        include_events=req.include_events,
    )
    return {"task_id": task_id}


@router.get("/download/{task_id}", response_model=FetchStatusAnswer, response_model_exclude_unset=True)
def download_status(task_id: str, trapper: FromDishka[TrapperService]) -> dict:
    """Poll the status of a Camtrap DP download task."""
    status = trapper.download_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status


@router.post("/download/{task_id}/resume", response_model=TaskAnswer, response_model_exclude_unset=True)
async def resume_download(task_id: str, req: TrapperCredentials, trapper: FromDishka[TrapperService]) -> dict:
    """Resumes an interrupted Trapper fetch — same project/deployment as
    the original request (persisted in the session; url isn't secret, so
    it's reused from there too), with freshly-supplied username/password
    (never persisted — see modules.sessions)."""
    _url, username, password = _resolve(trapper, req)
    try:
        resumed_task_id = trapper.resume_download(task_id, username=username, password=password)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"task_id": resumed_task_id}

