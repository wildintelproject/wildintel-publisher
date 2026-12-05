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

router = APIRouter(prefix="/api/camtrapdp", tags=["camtrapdp"], route_class=DishkaSyncRoute)


@router.post("/fetch-archive", response_model=TaskAnswer, response_model_exclude_unset=True)
async def fetch_archive(req: CamtrapDPArchiveFetchRequest, sources: FromDishka[CamtrapSourceService]) -> dict:
    """Start fetching req.url as a background task. Returns a task_id; poll
    GET /api/camtrapdp/fetch-archive/{task_id} for status."""
    task_id = sources.start_fetch(req.url, clear_cache=req.clear_cache)
    return {"task_id": task_id}


@router.post("/resolve-local-source", response_model=LocalSourceAnswer, response_model_exclude_unset=True)
def resolve_local_source(req: LocalSourceResolveRequest, sources: FromDishka[CamtrapSourceService]) -> dict:
    """Copies req.path's core Camtrap DP files into an app-owned working
    directory (inside a session — see modules.sessions) and validates
    it. Synchronous — unlike fetch-archive/Trapper's download, this never
    touches the network, so it returns immediately instead of a task_id to
    poll; the response's own "taskId" is what the caller should thread
    through as req.session_task_id on every later call for this same form,
    and into generate-metadata/publish-start afterwards."""
    return sources.resolve_local_source(req.path, task_id=req.session_task_id)


@router.get("/fetch-archive/{task_id}", response_model=FetchStatusAnswer, response_model_exclude_unset=True)
def fetch_archive_status(task_id: str, sources: FromDishka[CamtrapSourceService]) -> dict:
    """Poll the status of a Camtrap DP archive fetch task."""
    status = sources.fetch_status(task_id)
    if status is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return status


@router.post("/fetch-archive/{task_id}/resume", response_model=TaskAnswer, response_model_exclude_unset=True)
async def resume_fetch_archive(task_id: str, sources: FromDishka[CamtrapSourceService]) -> dict:
    """Resumes an interrupted public-URL fetch — same url as the original
    request (persisted in the session); no credentials to re-enter."""
    try:
        resumed_task_id = sources.resume_fetch(task_id)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"task_id": resumed_task_id}

