"""FastAPI router — multi-repo publish (upload phase for every selected
repo, then a cross-repo DOI populate pass, then the release/lock phase for
all of them). See services.publish_orchestrator for the actual flow;
services.doi_populate for the generic DOI cross-referencing logic."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.products.infrastructure import product

from wildintel_publisher.entrypoints.api.requests import PublishAllRequest, RepoPublishConfig, ResumePublishRequest
from wildintel_publisher.modules.b2share.infrastructure import b2share_service
from wildintel_publisher.modules.gbif.infrastructure import gbif_service
from wildintel_publisher.modules.hfh.infrastructure import hfh_service
from wildintel_publisher.modules.publishing.infrastructure import previous_version_service, publish_orchestrator
from wildintel_publisher.modules.sessions.infrastructure import session_store
from wildintel_publisher.modules.zenodo.infrastructure import zenodo_service
from wildintel_publisher.modules.publishing.infrastructure.previous_version_service import PreviousVersion, PreviousVersionRequest

router = APIRouter(prefix="/api/publish", tags=["publish"])


def _resolve_repo_config(
    cfg: RepoPublishConfig, *, version: str | None, timeout: int | None, dry_run: bool,
) -> dict:
    """Validates/resolves what each single-repo publish router already did
    (token fallback to settings.toml, required fields, output_dir default)
    before handing the config off to the orchestrator — see
    services.hfh_service/zenodo_service/b2share_service's own resolve_token/
    save_config, reused here unchanged.

    In dry_run, none of that applies: no token/repo_id/community_id is
    required (the publish never actually reaches a real repository, so
    there's nothing to authenticate against or create), and nothing gets
    written to settings.toml — a dry run must not have side effects on the
    user's saved configuration."""
    data = cfg.model_dump()
    data["version"] = version
    data["timeout"] = timeout

    if dry_run:
        data["token"] = cfg.token or "dry-run"
        if not data.get("output_dir"):
            get_output_dir = {
                "hfh": hfh_service.get_hfh_output_dir,
                "zenodo": zenodo_service.get_zenodo_output_dir,
                "b2share": b2share_service.get_b2share_output_dir,
                "gbif": gbif_service.get_gbif_output_dir,
            }[cfg.repo]
            data["output_dir"] = str(get_output_dir())
        return data

    if cfg.repo == "hfh":
        if not cfg.repo_id:
            raise HTTPException(400, "Missing the HuggingFace Hub repository (user_or_org/dataset).")
        try:
            data["token"] = hfh_service.resolve_token(cfg.token)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        hfh_service.save_config(cfg.repo_id, cfg.token)
        if not data.get("output_dir"):
            data["output_dir"] = str(hfh_service.get_hfh_output_dir())
    elif cfg.repo == "zenodo":
        try:
            data["token"] = zenodo_service.resolve_token(cfg.token, cfg.environment)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        zenodo_service.save_config(cfg.environment, cfg.communities, cfg.token)
        if not data.get("output_dir"):
            data["output_dir"] = str(zenodo_service.get_zenodo_output_dir())
    elif cfg.repo == "b2share":
        if not cfg.community_id:
            raise HTTPException(400, "Missing the EUDAT B2SHARE community UUID.")
        try:
            data["token"] = b2share_service.resolve_token(cfg.token, cfg.environment)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        b2share_service.save_config(cfg.environment, cfg.community_id, cfg.token)
        if not data.get("output_dir"):
            data["output_dir"] = str(b2share_service.get_b2share_output_dir())
    elif cfg.repo == "gbif":
        if not cfg.archive_url:
            raise HTTPException(400, "Missing the archive URL where the Camtrap DP is already hosted.")
        if not cfg.publishing_organization_key or not cfg.installation_key:
            raise HTTPException(400, "Missing the GBIF publishing organization/installation UUID.")
        try:
            data["username"], data["password"] = gbif_service.resolve_credentials(cfg.username, cfg.password, cfg.environment)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        gbif_service.save_config(
            cfg.environment, cfg.publishing_organization_key, cfg.installation_key,
            cfg.registry_language, cfg.username, cfg.password,
        )
        if not data.get("output_dir"):
            data["output_dir"] = str(gbif_service.get_gbif_output_dir())

    return data


def _drop_the_last_output(resolved_repos: list[dict], input_dir: Path) -> None:
    """A YOLO dataset publishes like a pipe: each repo hands the next one what it needs, and the
    last one hands nothing on, so it gets no output folder. (Its record — DOI, URL — is in the
    publication's report.) Any other product keeps one output folder per repo."""
    try:
        product_type = product.read_metadata_json(input_dir)["product_type"]
    except RuntimeError:
        return
    if product_type == product.YOLO and resolved_repos:
        resolved_repos[-1]["output_dir"] = None


@router.post("/start")
async def start(req: PublishAllRequest) -> dict:
    """Starts the whole multi-repo publish as one background task. Returns
    a task_id; poll GET /api/publish/{task_id} for a per-repo status dict."""
    if not req.repos:
        raise HTTPException(400, "No repositories to publish to.")

    # The wizard's own toggleRepo already forces this order client-side (see
    # WizardPage.tsx) — GBIF's own archive_url is typically derived from
    # Hugging Face Hub's repo_id, and services.publish_orchestrator reads
    # GBIF's metadata.json from its own turn in the chain, which only picks
    # up Hugging Face Hub's mirror-mode updates (e.g. "homepage" — see
    # product.write_homepage) if Hugging Face Hub already had its turn.
    # Enforced again here so a request that bypasses the wizard UI (a direct
    # API call) can't silently end up with a stale/wrong GBIF registration.
    repo_names = [cfg.repo for cfg in req.repos]
    if "hfh" in repo_names and "gbif" in repo_names and repo_names.index("hfh") > repo_names.index("gbif"):
        raise HTTPException(400, "Hugging Face Hub must be listed before GBIF when both are selected.")

    if req.session_task_id:
        existing = session_store.read_manifest(req.session_task_id)
        if existing and existing.get("phase") == "publishing" and existing.get("status") == "running":
            raise HTTPException(409, "This session is already publishing — resume it instead of starting a new one.")

    resolved_repos = [
        _resolve_repo_config(cfg, version=req.version, timeout=req.timeout, dry_run=req.dry_run)
        for cfg in req.repos
    ]

    _drop_the_last_output(resolved_repos, Path(req.input_dir))

    task_id = publish_orchestrator.start_publish_all_task(
        input_dir=Path(req.input_dir), repos=resolved_repos, primary_doi_source=req.primary_doi_source,
        dry_run=req.dry_run, media_dir=Path(req.media_dir) if req.media_dir else None,
        task_id=req.session_task_id,
    )
    return {"task_id": task_id}


@router.get("/sessions")
def sessions() -> list[dict]:
    """Publish sessions an earlier interrupted run left on disk — offered by
    the web app on startup so the user can resume (or discard) instead of
    starting over. Never includes credentials (session.json never stores
    them — see services.publish_orchestrator)."""
    return publish_orchestrator.list_unfinished_sessions()


@router.post("/sessions/{task_id}/resume")
async def resume(task_id: str, req: ResumePublishRequest) -> dict:
    """Resumes an interrupted session — same repos/order as the original
    run, with freshly-supplied credentials (never persisted, so always
    required again here). Already-finished repos, already-downloaded
    images, and (for Zenodo/B2SHARE) already-uploaded files are skipped —
    see services.publish_orchestrator."""
    resolved_repos = [
        _resolve_repo_config(cfg, version=req.version, timeout=req.timeout, dry_run=False)
        for cfg in req.repos
    ]
    manifest_input_dir = (session_store.read_manifest(task_id) or {}).get("input_dir")
    if manifest_input_dir:
        _drop_the_last_output(resolved_repos, Path(manifest_input_dir))
    try:
        resumed_task_id = publish_orchestrator.resume_publish_all_task(task_id, resolved_repos)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"task_id": resumed_task_id}


@router.delete("/sessions/{task_id}")
def discard(task_id: str) -> dict:
    """Permanently discards an interrupted session instead of resuming it."""
    publish_orchestrator.discard_session(task_id)
    return {"status": "discarded"}


@router.post("/{task_id}/cancel")
def cancel(task_id: str) -> dict:
    """Stop button: the run ends before the next repository starts (see publish_orchestrator.cancel_publish_task)."""
    if not publish_orchestrator.cancel_publish_task(task_id):
        raise HTTPException(404, f"No running publish task {task_id!r}.")
    return {"status": "cancelling"}


@router.get("/{task_id}")
def status(task_id: str) -> dict:
    """Poll the status of a multi-repo publish task — {"status", "repos":
    {repo: {"status", "stage", "error", "repo_url", "doi", "pid",
    "output_dir", "doi_synced_to_hfh"}}, "error", "created_at", "finished_at"}."""
    result = publish_orchestrator.get_publish_task_status(task_id)
    if result is None:
        raise HTTPException(404, f"Task {task_id!r} not found.")
    return result


@router.post("/previous-version")
def previous_version(req: PreviousVersionRequest) -> PreviousVersion:
    """For the wizard's "new version of an already published dataset":
    finds that dataset's latest version on every repository it can reach
    from req's one identifier (see services.previous_version_service)."""
    try:
        return previous_version_service.lookup(req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(404, str(exc)) from exc
