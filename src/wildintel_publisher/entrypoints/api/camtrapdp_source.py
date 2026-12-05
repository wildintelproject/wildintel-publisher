"""FastAPI router — fetching a Camtrap DP from a public URL pointing to a
zip archive (Camtrap DP's third source-obtaining step, alongside Trapper —
api/trapper.py — and a local directory, see
CamtrapSourceService)."""
from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    LocalSourceResolveRequest,
)
from wildintel_publisher.modules.sources.infrastructure.api_schemas import (
    CamtrapDPArchiveFetchRequest,
)
from wildintel_publisher.modules.sources.domain.ports import CamtrapSourceService
from wildintel_publisher.shared.answers import (
    FetchStatusAnswer,
    LocalSourceAnswer,
    TaskAnswer,
)
from wildintel_publisher.shared.errors import AlreadyRunning

router = APIRouter(prefix="/api/camtrapdp", tags=["camtrapdp"], route_class=DishkaSyncRoute)


@router.post("/fetch-archive", response_model=TaskAnswer, response_model_exclude_unset=True)
async def fetch_archive(req: CamtrapDPArchiveFetchRequest, sources: FromDishka[CamtrapSourceService]) -> dict:
    """Starts fetching a zip with a Camtrap DP; poll ``GET /api/camtrapdp/fetch-archive/{task_id}``.

    \f

    Args:
        req: The address.
        sources: The sources.

    Returns:
        The id of the task.
    """
    task_id = sources.start_fetch(req.url, clear_cache=req.clear_cache)
    return {"task_id": task_id}


@router.post("/resolve-local-source", response_model=LocalSourceAnswer, response_model_exclude_unset=True)
def resolve_local_source(req: LocalSourceResolveRequest, sources: FromDishka[CamtrapSourceService]) -> dict:
    """Copies the files of a Camtrap DP folder into a session and validates them, at once. The ``taskId`` it answers is given back on the later calls of the same form.

    \f

    Args:
        req: The folder and the session.
        sources: The sources.

    Returns:
        Whether it is valid, and where the copy is.
    """
    return sources.resolve_local_source(req.path, task_id=req.session_task_id)


@router.get("/fetch-archive/{task_id}", response_model=FetchStatusAnswer, response_model_exclude_unset=True)
def fetch_archive_status(task_id: str, sources: FromDishka[CamtrapSourceService]) -> dict:
    """How a fetch goes.

    \f

    Args:
        task_id: The task.
        sources: The sources.

    Returns:
        Its status.

    Raises:
        HTTPException: 404 if the task is not known.
    """
    status = sources.fetch_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status


@router.post("/fetch-archive/{task_id}/resume", response_model=TaskAnswer, response_model_exclude_unset=True)
async def resume_fetch_archive(task_id: str, sources: FromDishka[CamtrapSourceService]) -> dict:
    """Repeats an interrupted fetch of a zip, from the same address.

    \f

    Args:
        task_id: The task.
        sources: The sources.

    Returns:
        The id of the task.

    Raises:
        HTTPException: 400 if the session is not an interrupted one of this source, 409 if it is running.
    """
    try:
        resumed_task_id = sources.resume_fetch(task_id)
    except AlreadyRunning as exc:
        raise HTTPException(409, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"task_id": resumed_task_id}

