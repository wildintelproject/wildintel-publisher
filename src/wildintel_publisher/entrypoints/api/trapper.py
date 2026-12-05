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
from wildintel_publisher.shared.errors import AlreadyRunning

router = APIRouter(prefix="/api/trapper", tags=["trapper"], route_class=DishkaSyncRoute)
logger = logging.getLogger(__name__)


def _http_exc(exc: Exception) -> HTTPException:
    """What a failure of Trapper answers.

    Args:
        exc: The failure.

    Returns:
        401, 403, 404, 502, 504 or 400.
    """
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
    """The connection of a request, its blanks filled.

    Args:
        trapper: Trapper.
        req: The request.

    Returns:
        The address, user and password.

    Raises:
        HTTPException: 400 naming what is missing.
    """
    try:
        return trapper.resolve_credentials(req.url, req.username, req.password)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/config", response_model=TrapperConfigAnswer, response_model_exclude_unset=True)
def get_config(trapper: FromDishka[TrapperService]) -> dict:
    """The saved connection to Trapper, without its password.

    \f

    Args:
        trapper: Trapper.

    Returns:
        It.
    """
    return trapper.connection_defaults()


@router.post("/test-connection", response_model=TrapperConnectionAnswer, response_model_exclude_unset=True)
def test_connection(req: TrapperCredentials, trapper: FromDishka[TrapperService]) -> dict:
    """Checks a connection to Trapper and, once it works, saves it.

    \f

    Args:
        req: The connection.
        trapper: Trapper.

    Returns:
        How many research projects it sees.

    Raises:
        HTTPException: as ``_http_exc`` says.
    """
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
    """The research projects the user can see.

    \f

    Args:
        req: The connection.
        trapper: Trapper.

    Returns:
        Them.

    Raises:
        HTTPException: as ``_http_exc`` says.
    """
    url, username, password = _resolve(trapper, req)
    try:
        return {"results": trapper.list_research_projects(url, username, password)}
    except Exception as exc:
        raise _http_exc(exc) from exc


@router.post("/classification-projects", response_model=ClassificationProjectsAnswer, response_model_exclude_unset=True)
def classification_projects(req: ClassificationProjectsRequest, trapper: FromDishka[TrapperService]) -> dict:
    """The classification projects of a research project.

    \f

    Args:
        req: The connection and the project.
        trapper: Trapper.

    Returns:
        Them.

    Raises:
        HTTPException: as ``_http_exc`` says.
    """
    url, username, password = _resolve(trapper, req)
    try:
        return {"results": trapper.list_classification_projects(
            url, username, password, req.research_project_pk,
        )}
    except Exception as exc:
        raise _http_exc(exc) from exc


@router.post("/deployments", response_model=DeploymentsAnswer, response_model_exclude_unset=True)
def deployments(req: DeploymentsRequest, trapper: FromDishka[TrapperService]) -> dict:
    """The deployments of a classification project.

    \f

    Args:
        req: The connection and the project.
        trapper: Trapper.

    Returns:
        Them.

    Raises:
        HTTPException: as ``_http_exc`` says.
    """
    url, username, password = _resolve(trapper, req)
    try:
        return {"results": trapper.list_deployments(
            url, username, password, req.classification_project_pk,
        )}
    except Exception as exc:
        raise _http_exc(exc) from exc


@router.post("/download", response_model=TaskAnswer, response_model_exclude_unset=True)
async def download(req: DownloadRequest, trapper: FromDishka[TrapperService]) -> dict:
    """Starts fetching the Camtrap DP of a project; poll ``GET /api/trapper/download/{task_id}``.

    \f

    Args:
        req: What to fetch.
        trapper: Trapper.

    Returns:
        The id of the task.

    Raises:
        HTTPException: 400 if a credential is missing.
    """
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
    """How a download goes.

    \f

    Args:
        task_id: The task.
        trapper: Trapper.

    Returns:
        Its status.

    Raises:
        HTTPException: 404 if the task is not known.
    """
    status = trapper.download_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status


@router.post("/download/{task_id}/resume", response_model=TaskAnswer, response_model_exclude_unset=True)
async def resume_download(task_id: str, req: TrapperCredentials, trapper: FromDishka[TrapperService]) -> dict:
    """Repeats an interrupted download, with the user and password given again.

    \f

    Args:
        task_id: The task.
        req: The credentials.
        trapper: Trapper.

    Returns:
        The id of the task.

    Raises:
        HTTPException: 400 if the session is not an interrupted one of this source, 409 if it is running.
    """
    _url, username, password = _resolve(trapper, req)
    try:
        resumed_task_id = trapper.resume_download(task_id, username=username, password=password)
    except AlreadyRunning as exc:
        raise HTTPException(409, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"task_id": resumed_task_id}

