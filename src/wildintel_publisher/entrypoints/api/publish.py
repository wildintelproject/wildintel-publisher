"""FastAPI router — multi-repo publish (upload phase for every selected
repo, then a cross-repo DOI populate pass, then the release/lock phase for
all of them). See PublishingService for the actual flow;
PublishingService.populate for the generic DOI cross-referencing logic."""
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.publishing.infrastructure.api_schemas import (
    PreviousVersionRequest,
    PublishAllRequest,
    RepoPublishConfig,
    ResumePublishRequest,
)
from wildintel_publisher.modules.publishing.domain.ports import PublishingService
from wildintel_publisher.modules.publishing.domain.previous import PreviousVersion
from wildintel_publisher.modules.sessions.domain.ports import SessionsService
from wildintel_publisher.shared.errors import InvalidRequest
from wildintel_publisher.modules.publishing.infrastructure.api_schemas import (
    PublicationStateAnswer,
    PublishSessionAnswer,
    PublishStatusAnswer,
)
from wildintel_publisher.shared.answers import (
    TaskAnswer,
)

router = APIRouter(prefix="/api/publish", tags=["publish"], route_class=DishkaSyncRoute)


def _prepare(
    publishing: PublishingService, repos: list[RepoPublishConfig], *, version: str | None, timeout: int | None,
    dry_run: bool, input_dir: Path | None,
) -> list[dict]:
    """What the user chose, completed to publish with; what is missing or wrong is a 400."""
    try:
        return publishing.prepare_repos(
            [cfg.model_dump() for cfg in repos], version=version, timeout=timeout, dry_run=dry_run, input_dir=input_dir,
        )
    except (InvalidRequest, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/start", response_model=TaskAnswer, response_model_exclude_unset=True)
async def start(req: PublishAllRequest, publishing: FromDishka[PublishingService], sessions_service: FromDishka[SessionsService]) -> dict:
    """Starts the whole multi-repo publish as one background task. Returns
    a task_id; poll GET /api/publish/{task_id} for a per-repo status dict."""
    if not req.repos:
        raise HTTPException(400, "No repositories to publish to.")

    if req.session_task_id:
        existing = sessions_service.read_manifest(req.session_task_id)
        if existing and existing.get("phase") == "publishing" and existing.get("status") == "running":
            raise HTTPException(409, "This session is already publishing — resume it instead of starting a new one.")

    resolved_repos = _prepare(
        publishing, req.repos, version=req.version, timeout=req.timeout, dry_run=req.dry_run, input_dir=Path(req.input_dir),
    )

    task_id = publishing.start(
        input_dir=Path(req.input_dir), repos=resolved_repos, primary_doi_source=req.primary_doi_source,
        dry_run=req.dry_run, media_dir=Path(req.media_dir) if req.media_dir else None,
        task_id=req.session_task_id,
    )
    return {"task_id": task_id}


@router.get("/sessions", response_model=list[PublishSessionAnswer], response_model_exclude_unset=True)
def sessions(publishing: FromDishka[PublishingService]) -> list[dict]:
    """Publish sessions an earlier interrupted run left on disk — offered by
    the web app on startup so the user can resume (or discard) instead of
    starting over. Never includes credentials (session.json never stores
    them — see PublishingService)."""
    return publishing.unfinished_sessions()


@router.post("/sessions/{task_id}/resume", response_model=TaskAnswer, response_model_exclude_unset=True)
async def resume(task_id: str, req: ResumePublishRequest, publishing: FromDishka[PublishingService], sessions_service: FromDishka[SessionsService]) -> dict:
    """Resumes an interrupted session — same repos/order as the original
    run, with freshly-supplied credentials (never persisted, so always
    required again here). Already-finished repos, already-downloaded
    images, and (for Zenodo/B2SHARE) already-uploaded files are skipped —
    see PublishingService."""
    manifest_input_dir = (sessions_service.read_manifest(task_id) or {}).get("input_dir")
    resolved_repos = _prepare(
        publishing, req.repos, version=req.version, timeout=req.timeout, dry_run=False,
        input_dir=Path(manifest_input_dir) if manifest_input_dir else None,
    )
    try:
        resumed_task_id = publishing.resume(task_id, resolved_repos)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"task_id": resumed_task_id}


@router.delete("/sessions/{task_id}", response_model=PublicationStateAnswer, response_model_exclude_unset=True)
def discard(task_id: str, publishing: FromDishka[PublishingService]) -> dict:
    """Permanently discards an interrupted session instead of resuming it."""
    publishing.discard_session(task_id)
    return {"status": "discarded"}


@router.post("/{task_id}/cancel", response_model=PublicationStateAnswer, response_model_exclude_unset=True)
def cancel(task_id: str, publishing: FromDishka[PublishingService]) -> dict:
    """Stop button: the run ends before the next repository starts (see PublishingService.cancel)."""
    if not publishing.cancel(task_id):
        raise HTTPException(404, f"No running publish task {task_id!r}.")
    return {"status": "cancelling"}


@router.get("/{task_id}", response_model=PublishStatusAnswer, response_model_exclude_unset=True)
def status(task_id: str, publishing: FromDishka[PublishingService]) -> dict:
    """Poll the status of a multi-repo publish task — {"status", "repos":
    {repo: {"status", "stage", "error", "repo_url", "doi", "pid",
    "output_dir", "doi_synced_to_hfh"}}, "error", "created_at", "finished_at"}."""
    result = publishing.status(task_id)
    if result is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return result


@router.post("/previous-version")
def previous_version(req: PreviousVersionRequest, publishing: FromDishka[PublishingService]) -> PreviousVersion:
    """For the wizard's "new version of an already published dataset":
    finds that dataset's latest version on every repository it can reach
    from req's one identifier (see PublishingService.find_previous_version)."""
    try:
        return publishing.find_previous_version(req.repo, req.identifier)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(404, str(exc)) from exc
