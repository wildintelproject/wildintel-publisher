"""FastAPI router — fetching a Camtrap DP from an Agouti project (see AgoutiService)."""
from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.sources.domain.ports import AgoutiConnection, AgoutiService
from wildintel_publisher.modules.sources.infrastructure.api_schemas import (
    AgoutiConfigAnswer,
    AgoutiCredentials,
    AgoutiDownloadRequest,
    AgoutiProjectsAnswer,
)
from wildintel_publisher.shared.answers import FetchStatusAnswer, TaskAnswer
from wildintel_publisher.shared.errors import AlreadyRunning

router = APIRouter(prefix="/api/agouti", tags=["agouti"], route_class=DishkaSyncRoute)


def _resolve(agouti: AgoutiService, req: AgoutiCredentials) -> AgoutiConnection:
    """The connection of a request, its blanks filled.

    Args:
        agouti: Agouti.
        req: The request.

    Returns:
        The connection.

    Raises:
        HTTPException: 400 if there is no key.
    """
    try:
        return agouti.resolve_connection(str(req.base_url) if req.base_url else None, req.api_key)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/config", response_model=AgoutiConfigAnswer, response_model_exclude_unset=True)
def get_config(agouti: FromDishka[AgoutiService]) -> dict:
    """The saved address of Agouti and whether there is a key, never the key itself.

    \f

    Args:
        agouti: Agouti.

    Returns:
        Them.
    """
    return agouti.connection_defaults()


@router.post("/projects", response_model=AgoutiProjectsAnswer, response_model_exclude_unset=True)
def projects(req: AgoutiCredentials, agouti: FromDishka[AgoutiService]) -> dict:
    """The projects of the key's user. A connection that works is saved.

    \f

    Args:
        req: The connection.
        agouti: Agouti.

    Returns:
        Them.

    Raises:
        HTTPException: 400 if there is no key.
    """
    connection = _resolve(agouti, req)
    results = agouti.list_projects(connection)
    agouti.save_connection(connection)
    return {"results": results}


@router.post("/download", response_model=TaskAnswer, response_model_exclude_unset=True)
async def download(req: AgoutiDownloadRequest, agouti: FromDishka[AgoutiService]) -> dict:
    """Starts fetching the Camtrap DP of a project; poll ``GET /api/agouti/download/{task_id}``.

    \f

    Args:
        req: What to fetch.
        agouti: Agouti.

    Returns:
        The id of the task.

    Raises:
        HTTPException: 400 if there is no key.
    """
    return {"task_id": agouti.start_download(_resolve(agouti, req), req.project_id, clear_cache=req.clear_cache)}


@router.get("/download/{task_id}", response_model=FetchStatusAnswer, response_model_exclude_unset=True)
def download_status(task_id: str, agouti: FromDishka[AgoutiService]) -> dict:
    """How a download goes.

    \f

    Args:
        task_id: The task.
        agouti: Agouti.

    Returns:
        Its status.

    Raises:
        HTTPException: 404 if the task is not known.
    """
    status = agouti.download_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status


@router.post("/download/{task_id}/resume", response_model=TaskAnswer, response_model_exclude_unset=True)
async def resume_download(task_id: str, req: AgoutiCredentials, agouti: FromDishka[AgoutiService]) -> dict:
    """Repeats an interrupted fetch; the key is given anew or is the saved one.

    \f

    Args:
        task_id: The task.
        req: The connection.
        agouti: Agouti.

    Returns:
        The id of the task.

    Raises:
        HTTPException: 400 if the session is not an interrupted one of this source, 409 if it is running.
    """
    connection = _resolve(agouti, req)
    try:
        return {"task_id": agouti.resume_download(task_id, connection)}
    except AlreadyRunning as exc:
        raise HTTPException(409, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
