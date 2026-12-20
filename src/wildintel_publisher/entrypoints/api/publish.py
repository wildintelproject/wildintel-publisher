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
from wildintel_publisher.modules.sources.domain.ports import AgoutiService, CamtrapSourceService, SoftwareSourceService, TrapperService
from wildintel_publisher.shared.errors import AlreadyRunning, InvalidRequest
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
    """What the user chose, completed to publish with.

    Args:
        publishing: Publishing.
        repos: What was chosen.
        version: The version.
        timeout: Seconds for one image.
        dry_run: Whether nothing is published.
        input_dir: The product.

    Returns:
        The configurations.

    Raises:
        HTTPException: 400 if something is missing or wrong.
    """
    try:
        return publishing.prepare_repos(
            [cfg.model_dump() for cfg in repos], version=version, timeout=timeout, dry_run=dry_run, input_dir=input_dir,
        )
    except (InvalidRequest, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/start", response_model=TaskAnswer, response_model_exclude_unset=True)
async def start(req: PublishAllRequest, publishing: FromDishka[PublishingService], sessions_service: FromDishka[SessionsService]) -> dict:
    """Starts publishing to several repositories in the background; poll ``GET /api/publish/{task_id}``.

    \f

    Args:
        req: What to publish and where.
        publishing: Publishing.
        sessions_service: The sessions.

    Returns:
        The id of the task.

    Raises:
        HTTPException: 400 if there are no repositories or something is wrong, 409 if the session is already publishing.
    """
    if not req.repos:
        raise HTTPException(400, "No repositories to publish to.")

    if req.session_task_id:
        existing = sessions_service.read_manifest(req.session_task_id)
        if existing and existing.get("phase") == "publishing" and existing.get("status") == "running":
            raise HTTPException(409, "This session is already publishing — resume it instead of starting a new one.")

    resolved_repos = _prepare(
        publishing, req.repos, version=req.version, timeout=req.timeout, dry_run=req.dry_run, input_dir=Path(req.input_dir),
    )

    try:
        task_id = publishing.start(
            input_dir=Path(req.input_dir), repos=resolved_repos, primary_doi_source=req.primary_doi_source,
            dry_run=req.dry_run, media_dir=Path(req.media_dir) if req.media_dir else None,
            task_id=req.session_task_id,
        )
    except AlreadyRunning as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"task_id": task_id}


@router.get("/sessions", response_model=list[PublishSessionAnswer], response_model_exclude_unset=True)
def sessions(publishing: FromDishka[PublishingService]) -> list[dict]:
    """The publications left unfinished, offered on startup to be resumed or discarded. They never hold credentials.

    \f

    Args:
        publishing: Publishing.

    Returns:
        What each session keeps.
    """
    return publishing.unfinished_sessions()


@router.post("/sessions/{task_id}/resume", response_model=TaskAnswer, response_model_exclude_unset=True)
async def resume(task_id: str, req: ResumePublishRequest, publishing: FromDishka[PublishingService], sessions_service: FromDishka[SessionsService]) -> dict:
    """Resumes an interrupted publication: the same repositories in the same order, with the credentials given again. What is already done is not done again.

    \f

    Args:
        task_id: The run.
        req: The repositories.
        publishing: Publishing.
        sessions_service: The sessions.

    Returns:
        The id of the task.

    Raises:
        HTTPException: 400 if it cannot be resumed so, 409 if it is running.
    """
    manifest = sessions_service.read_manifest(task_id) or {}
    manifest_input_dir = manifest.get("input_dir")
    resolved_repos = _prepare(
        publishing, req.repos, version=req.version, timeout=req.timeout,
        dry_run=bool(manifest.get("dry_run")),  # what the run was, so that a dry one asks for no credentials
        input_dir=Path(manifest_input_dir) if manifest_input_dir else None,
    )
    try:
        resumed_task_id = publishing.resume(task_id, resolved_repos)
    except AlreadyRunning as exc:
        raise HTTPException(409, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"task_id": resumed_task_id}


@router.delete("/sessions/{task_id}", response_model=PublicationStateAnswer, response_model_exclude_unset=True)
def discard(
    task_id: str, publishing: FromDishka[PublishingService], trapper: FromDishka[TrapperService],
    agouti: FromDishka[AgoutiService], archives: FromDishka[CamtrapSourceService],
    software: FromDishka[SoftwareSourceService],
) -> dict:
    """Discards an interrupted publication for good.

    \f

    Args:
        task_id: The run.
        publishing: Publishing.
        trapper: Downloads from TRAPPER.
        agouti: Downloads from Agouti.
        archives: Fetches from an address.
        software: Clones.

    Returns:
        That it was discarded.

    Raises:
        HTTPException: 409 if its fetch or publication is going.
    """
    # A session may be of a fetch that has not reached publishing, whose folder must not be taken from under it either.
    fetches = (trapper.download_status, agouti.download_status, archives.fetch_status, software.clone_status)
    try:
        if any((status(task_id) or {}).get("status") == "running" for status in fetches):
            raise AlreadyRunning("This download is still running — wait for it to finish before discarding it.")
        publishing.discard_session(task_id)
    except AlreadyRunning as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"status": "discarded"}


@router.post("/{task_id}/cancel", response_model=PublicationStateAnswer, response_model_exclude_unset=True)
def cancel(task_id: str, publishing: FromDishka[PublishingService]) -> dict:
    """Stop button: the run ends before the next upload or release.

    \f

    Args:
        task_id: The run.
        publishing: Publishing.

    Returns:
        That it is stopping.

    Raises:
        HTTPException: 404 if no such run is going.
    """
    if not publishing.cancel(task_id):
        raise HTTPException(404, f"No running publish task {task_id!r}.")
    return {"status": "cancelling"}


@router.get("/{task_id}", response_model=PublishStatusAnswer, response_model_exclude_unset=True)
def status(task_id: str, publishing: FromDishka[PublishingService]) -> dict:
    """Where a publication stands, and each of its repositories.

    \f

    Args:
        task_id: The run.
        publishing: Publishing.

    Returns:
        Its state.

    Raises:
        HTTPException: 404 if the task is not known.
    """
    result = publishing.status(task_id)
    if result is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return result


@router.post("/previous-version", response_model=PreviousVersion, response_model_exclude_unset=True)
def previous_version(req: PreviousVersionRequest, publishing: FromDishka[PublishingService]) -> PreviousVersion:
    """Finds the latest version of an already published dataset on every repository it can reach from one identifier.

    \f

    Args:
        req: The repository and the identifier.
        publishing: Publishing.

    Returns:
        What was found.

    Raises:
        HTTPException: 422 if the identifier is not one, 404 if it cannot be read.
    """
    try:
        return publishing.find_previous_version(req.repo, req.identifier)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(404, str(exc)) from exc
