"""FastAPI router — cloning a software application's source from a git
repository URL (the "software" product type's source-obtaining step, see
SoftwareSourceService)."""
from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.sources.infrastructure.api_schemas import (
    SoftwareCloneRequest,
)
from wildintel_publisher.modules.sources.domain.ports import SoftwareSourceService
from wildintel_publisher.shared.answers import (
    FetchStatusAnswer,
    TaskAnswer,
)

router = APIRouter(prefix="/api/software", tags=["software"], route_class=DishkaSyncRoute)


@router.post("/clone", response_model=TaskAnswer, response_model_exclude_unset=True)
async def clone(req: SoftwareCloneRequest, sources: FromDishka[SoftwareSourceService]) -> dict:
    """Start cloning req.url as a background task. Returns a task_id; poll
    GET /api/software/clone/{task_id} for status."""
    task_id = sources.start_clone(req.url, clear_cache=req.clear_cache)
    return {"task_id": task_id}


@router.get("/clone/{task_id}", response_model=FetchStatusAnswer, response_model_exclude_unset=True)
def clone_status(task_id: str, software: FromDishka[SoftwareSourceService]) -> dict:
    """Poll the status of a git clone task."""
    status = software.clone_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status


@router.post("/clone/{task_id}/resume", response_model=TaskAnswer, response_model_exclude_unset=True)
async def resume_clone(task_id: str, sources: FromDishka[SoftwareSourceService]) -> dict:
    """Resumes an interrupted git clone — same url as the original request
    (persisted in the session); no credentials to re-enter."""
    try:
        resumed_task_id = sources.resume_clone(task_id)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"task_id": resumed_task_id}

