"""FastAPI router — cloning a software application's source from a git
repository URL (the "software" product type's source-obtaining step, see
SoftwareSourceService)."""
from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.products.domain.ports import SoftwareService
from wildintel_publisher.modules.products.infrastructure.api_schemas import LocalSourceResolveRequest
from wildintel_publisher.modules.sources.infrastructure.api_schemas import (
    SoftwareCloneRequest,
)
from wildintel_publisher.modules.sources.domain.ports import SoftwareSourceService
from wildintel_publisher.shared.answers import (
    FetchStatusAnswer,
    LocalSourceAnswer,
    TaskAnswer,
)
from wildintel_publisher.shared.errors import AlreadyRunning

router = APIRouter(prefix="/api/software", tags=["software"], route_class=DishkaSyncRoute)


@router.post("/resolve-source", response_model=LocalSourceAnswer, response_model_exclude_unset=True)
def resolve_source(req: LocalSourceResolveRequest, software: FromDishka[SoftwareService]) -> dict:
    """Takes an application that is not a git address as source: a folder, a zip or the address of a zip.

    \f

    Args:
        req: The request.
        software: The software use cases.

    Returns:
        See ``SoftwareService.resolve_source``.
    """
    return software.resolve_source(req.path, task_id=req.session_task_id)


@router.post("/clone", response_model=TaskAnswer, response_model_exclude_unset=True)
def clone(req: SoftwareCloneRequest, sources: FromDishka[SoftwareSourceService]) -> dict:
    """Starts cloning a repository; poll ``GET /api/software/clone/{task_id}``.

    \f

    Args:
        req: The repository.
        sources: git.

    Returns:
        The id of the task.
    """
    task_id = sources.start_clone(req.url, clear_cache=req.clear_cache)
    return {"task_id": task_id}


@router.get("/clone/{task_id}", response_model=FetchStatusAnswer, response_model_exclude_unset=True)
def clone_status(task_id: str, software: FromDishka[SoftwareSourceService]) -> dict:
    """How a clone goes.

    \f

    Args:
        task_id: The task.
        software: git.

    Returns:
        Its status.

    Raises:
        HTTPException: 404 if the task is not known.
    """
    status = software.clone_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status


@router.post("/clone/{task_id}/resume", response_model=TaskAnswer, response_model_exclude_unset=True)
def resume_clone(task_id: str, sources: FromDishka[SoftwareSourceService]) -> dict:
    """Repeats an interrupted clone, from the same address.

    \f

    Args:
        task_id: The task.
        sources: git.

    Returns:
        The id of the task.

    Raises:
        HTTPException: 400 if the session is not an interrupted one of this source, 409 if it is running.
    """
    try:
        resumed_task_id = sources.resume_clone(task_id)
    except AlreadyRunning as exc:
        raise HTTPException(409, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"task_id": resumed_task_id}

