"""FastAPI router — cloning a software application's source from a git
repository URL (the "software" product type's source-obtaining step, see
SoftwareSourceService)."""
from __future__ import annotations

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.entrypoints import wiring
from wildintel_publisher.entrypoints.api.requests import SoftwareCloneRequest
from wildintel_publisher.modules.sources.domain.ports import SoftwareSourceService

router = APIRouter(prefix="/api/software", tags=["software"])
sync_router = APIRouter(route_class=DishkaSyncRoute)


@router.post("/clone")
async def clone(req: SoftwareCloneRequest) -> dict:
    """Start cloning req.url as a background task. Returns a task_id; poll
    GET /api/software/clone/{task_id} for status."""
    task_id = wiring.build_software_source().start_clone(req.url, clear_cache=req.clear_cache)
    return {"task_id": task_id}


@sync_router.get("/clone/{task_id}")
def clone_status(task_id: str, software: FromDishka[SoftwareSourceService]) -> dict:
    """Poll the status of a git clone task."""
    status = software.clone_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status


@router.post("/clone/{task_id}/resume")
async def resume_clone(task_id: str) -> dict:
    """Resumes an interrupted git clone — same url as the original request
    (persisted in the session); no credentials to re-enter."""
    try:
        resumed_task_id = wiring.build_software_source().resume_clone(task_id)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"task_id": resumed_task_id}


router.include_router(sync_router)
