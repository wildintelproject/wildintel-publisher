"""HuggingFace Hub publishing for the web backend — thin wrapper around
wildintel_publisher.modules.hfh.infrastructure.hfh.

No server-side session is kept: every call reads settings.toml fresh, and
the actual token is never returned to the frontend (same principle as
services.trapper_service — only whether one is already saved).

The publish pipeline itself (prepare -> upload -> release) reuses
wildintel_publisher.modules.hfh.infrastructure.hfh directly (the same functions
'hfh pipeline' calls in the CLI) — each step is synchronous and the whole
thing can take a while (image downloads, file uploads), so it runs as a
background asyncio task polled by task_id, same pattern as
trapper_service.start_download_task.
"""
from __future__ import annotations

import asyncio
import os
import shutil
import tempfile
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Callable, Optional, TypeVar

from dynaconf import loaders
from huggingface_hub import HfApi, hf_hub_download, snapshot_download, upload_file, whoami
from huggingface_hub.utils import EntryNotFoundError
from wildintel_publisher.modules.settings.infrastructure.config import active_config_file, get_hfh_output_dir, load_settings
from wildintel_publisher.modules.products.infrastructure import common as camtrapdp_common
from wildintel_publisher.modules.hfh.infrastructure import hfh as hfh_service
from wildintel_publisher.modules.products.infrastructure import product

HF_TOKEN_ENV_VAR = "HF_TOKEN"

DEFAULT_VERSION = hfh_service.DEFAULT_VERSION
DEFAULT_TIMEOUT = hfh_service.DEFAULT_IMAGE_TIMEOUT

# Simple in-memory task store {task_id: {status, stage, repo_url, output_dir,
# error}} — same one-process, no-persistence trade-off as trapper_service's
# own _download_tasks. output_dir reflects output_mode (see start_publish_task)
# and is what the frontend chains as the next repo's inputDir.
_publish_tasks: dict[str, dict[str, Any]] = {}


def get_connection_defaults() -> dict:
    """Current HFH defaults from settings.toml. The token itself is never
    returned — only whether one is already saved."""
    settings = load_settings()
    return {
        "username": settings.HFH.username,
        "output_dir": str(get_hfh_output_dir()),
        "version": DEFAULT_VERSION,
        "timeout": DEFAULT_TIMEOUT,
        "has_token": bool(os.environ.get(HF_TOKEN_ENV_VAR) or settings.HFH.token),
    }


def list_my_datasets(token: str) -> list[dict]:
    """Datasets owned by the token's own user and by the organizations it
    belongs to — the wizard's "new version" picker lists them (see
    PublicationKindPicker), same shape as Zenodo/B2SHARE's own search_*
    helpers: its dataset card's pretty_name as title (the README front
    matter this tool writes), and its highest version tag."""
    from wildintel_publisher.modules.publishing.infrastructure.previous_version_service import highest_version

    info = whoami(token=token)
    owners = [info.get("name"), *(org.get("name") for org in info.get("orgs") or [])]
    api = HfApi(token=token)
    datasets = [
        dataset for owner in filter(None, owners)
        for dataset in api.list_datasets(author=owner, expand=["cardData", "lastModified"])
    ]

    def tags(repo_id: str) -> list[str]:
        try:
            return [tag.name for tag in api.list_repo_refs(repo_id, repo_type="dataset").tags]
        except Exception:
            return []

    with ThreadPoolExecutor(max_workers=8) as pool:
        versions = dict(zip([d.id for d in datasets], pool.map(lambda d: highest_version(tags(d.id)), datasets)))
    return sorted(
        (
            {
                "id": d.id, "title": getattr(d.card_data, "pretty_name", None) or d.id,
                "version": versions.get(d.id),
                # A Hub dataset has no publication date of its own: its
                # last change is when its latest version was published.
                "published": d.last_modified.date().isoformat() if getattr(d, "last_modified", None) else None,
            }
            for d in datasets
        ),
        key=lambda d: d["title"].lower(),
    )


def repo_exists(repo_id: str, token: str | None) -> bool:
    return hfh_service._repo_exists(HfApi(token=token), repo_id, token)


def resolve_token(token: str | None) -> str:
    """Mirrors commands/hfh.py's own _require_token: the HF_TOKEN environment
    variable takes priority, then whatever's saved in settings.toml.

    Raises:
        ValueError: if no token is available from any source.
    """
    settings = load_settings()
    resolved = token or os.environ.get(HF_TOKEN_ENV_VAR) or settings.HFH.token
    if not resolved:
        raise ValueError("Missing HuggingFace Hub token — provide one, or save it in the configuration first.")
    return resolved


def save_config(repo_id: str | None, token: str | None) -> None:
    """Persists the HuggingFace Hub username/org and token into the shared
    settings.toml — called once a token has been verified (see the
    /test-token route). Only the username/org part of repo_id is kept
    (settings.HFH.username, not settings.HFH.repo_id): the dataset name
    itself is per-product (derived from metadata.json's title in the
    wizard) and shouldn't be remembered across different products. Rewrites
    the FULL Settings object (message/repository_code stay untouched), same
    footgun guard as trapper_service.save_credentials."""
    settings = load_settings()
    if repo_id:
        settings.HFH.username = repo_id.split("/", 1)[0]
    if token:
        settings.HFH.token = token
    loaders.toml_loader.write(str(active_config_file()), settings.model_dump(mode="json"), merge=False)


def test_token(token: str, repo_id: str | None = None, version: str | None = None) -> dict:
    """Verifies a HuggingFace Hub token with a single whoami() call, and —
    if both repo_id and version are given — warns upfront whether that
    version has already been published there (a tag with that name would
    already exist). This is only a heads-up at this point: publishing
    still enforces it for real (see hfh.upload_to_huggingface's own
    tag_exists check), this just lets the user notice and bump the version
    before spending time on a publish that would fail at the very end.

    Returns:
        {"ok": True, "username": "...", "version_conflict": bool}

    Raises:
        Whatever huggingface_hub.whoami raises for an invalid/expired token —
        left for the router to map to the appropriate HTTP status.
    """
    info = whoami(token=token)
    version_conflict = bool(repo_id and version and hfh_service.tag_exists(repo_id, version, token))
    return {"ok": True, "username": info.get("name"), "version_conflict": version_conflict}


# Copied into the user's configured output_dir in addition to the product's
# own core files: CITATION.cff/checksums-sha256.txt/README.md aren't part of
# any product's own format, but sync_doi_to_hfh/sync_pid_to_hfh (the "Sync
# DOI/PID to Hugging Face Hub" feature on the Zenodo/B2SHARE/GBIF forms)
# needs all three to exist here — CITATION.cff and README.md's own
# "## Citation" section both get the DOI/PID patched into them (see
# common.patch_citation_with_identifier/patch_readme_citation_url), and
# checksums need regenerating afterwards — dropping any of them would
# silently break that feature after publish (the CITATION.cff half would
# still work, README.md's own citation would just silently never update,
# with no error anywhere — this used to be the case). LICENSE/images/
# camtrapdp-local.zip have no such dependency, so they stay out.
KEPT_EXTRA_FILES = ["CITATION.cff", camtrapdp_common.CHECKSUM_FILENAME, "README.md"]


def copy_prepared_output_files(*, output_dir: Path, target_dir: Path) -> Path:
    """Copies the product's own core files (via its ProductAdapter's
    extract_core_files — see metadata.json's product_type) plus
    KEPT_EXTRA_FILES out of `output_dir` into `target_dir` — used to hand the
    user's configured output directory just the product's own files (with
    prepare_hfh_export/upload_to_huggingface's modifications applied:
    private media filtered out, media.csv rewritten to HF URLs in mirror
    mode), CITATION.cff and README.md, without the rest of the HFH-specific
    extras (LICENSE, images/, camtrapdp-local.zip) — those only ever exist
    in the temporary build directory used to stage the upload (see
    start_publish_task)."""
    target_dir.mkdir(parents=True, exist_ok=True)
    product_meta = product.read_metadata_json(output_dir)
    adapter = product.get_adapter(product_meta["product_type"])
    adapter.extract_core_files(output_dir, target_dir)
    product.copy_metadata_json(output_dir, target_dir)
    for filename in KEPT_EXTRA_FILES:
        source = output_dir / filename
        if source.is_file():
            shutil.copy2(source, target_dir / filename)
    return target_dir


def download_from_repo(*, repo_id: str, token: str, target_dir: Path) -> Path:
    """Downloads the dataset repo's current files (the ones that were just
    uploaded) into `target_dir` — used by the publish orchestrator when a repo's
    build directory is gone and a file is needed back."""
    target_dir.mkdir(parents=True, exist_ok=True)
    snapshot_download(repo_id=repo_id, repo_type="dataset", token=token, local_dir=str(target_dir))
    return target_dir


SYNC_FILENAMES = ("CITATION.cff", "README.md", "checksums-sha256.txt")
_T = TypeVar("_T")


def sync_in_repo(*, repo_id: str, token: str, commit_message: str, edit: Callable[[Path], Optional[_T]]) -> Optional[_T]:
    """Edits the DOI/PID-bearing files of an already-published dataset repo in
    place on the Hub: downloads CITATION.cff, README.md and
    checksums-sha256.txt (the three files a synced DOI changes) into a
    throwaway folder, lets `edit` rewrite them there, and uploads them back.
    No local export folder is involved, so it works from any computer.

    `edit` gets that folder and returns something truthy when it changed
    anything (e.g. the DOI); a falsy result uploads nothing. Its own
    checksums-sha256.txt would only list the files that were downloaded, so
    the repo's real one is kept and just the lines of the changed files are
    replaced.

    Raises:
        RuntimeError: if the repo has no CITATION.cff (not a published export).
    """
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for filename in SYNC_FILENAMES:
            try:
                hf_hub_download(repo_id=repo_id, repo_type="dataset", filename=filename, token=token, local_dir=str(folder))
            except EntryNotFoundError:
                continue
        if not (folder / "CITATION.cff").is_file():
            raise RuntimeError(f"{repo_id} has no CITATION.cff — publish the dataset there first.")

        sums_path = folder / "checksums-sha256.txt"
        repo_sums = sums_path.read_text(encoding="utf-8").splitlines() if sums_path.is_file() else None

        result = edit(folder)
        if not result:
            return result

        changed = ("CITATION.cff", "README.md")
        if repo_sums is not None:
            new_hashes = {name: camtrapdp_common.sha256_file(folder / name) for name in changed if (folder / name).is_file()}
            lines = [
                f"{new_hashes[line.split(None, 1)[1]]}  {line.split(None, 1)[1]}"
                if len(line.split(None, 1)) == 2 and line.split(None, 1)[1] in new_hashes else line
                for line in repo_sums
            ]
            sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        elif sums_path.is_file():
            sums_path.unlink()  # the repo had none: don't invent one from two files

        for filename in SYNC_FILENAMES:
            if (folder / filename).is_file():
                upload_file(
                    path_or_fileobj=str(folder / filename), path_in_repo=filename, repo_id=repo_id,
                    repo_type="dataset", token=token, commit_message=commit_message,
                )
        return result


def start_publish_task(
    *, input_dir: Path, output_dir: Path, version: str, timeout: int,
    repo_id: str, private: bool, token: str, mirror_images: bool = True,
    output_mode: str = "prepared",
) -> str:
    """Launches prepare_hfh_export -> upload_to_huggingface -> release_on_huggingface
    as a background asyncio task (via a worker thread, since each step is
    blocking) and returns a task_id immediately. Poll
    get_publish_task_status(task_id) for progress — 'stage' tells which of
    the three steps is currently running.

    mirror_images: True (mirror, default) downloads/uploads the images and
    rewrites media.csv's filePath to point to them; False (link) leaves
    media.csv untouched.

    prepare/upload always run against a throwaway temporary directory, never
    against `output_dir` directly — most of the HFH-specific extras they
    write (README.md, LICENSE, images/, camtrapdp-local.zip) only exist there
    and are discarded once the publish finishes. `output_dir` (the directory
    the user actually configured) only receives the core Camtrap DP files
    plus CITATION.cff/checksums-sha256.txt (kept because the "Sync DOI/PID to
    Hugging Face Hub" feature needs CITATION.cff to exist here) — see
    copy_prepared_output_files.

    output_mode controls what 'output_dir' in the final status is (used by
    the frontend as the next repo's inputDir when chaining publish steps):
    - 'prepared' (default): output_dir itself (the core Camtrap DP files).
    - 'passthrough': input_dir itself, unchanged — nothing new is written.
    """
    task_id = str(uuid.uuid4())
    _publish_tasks[task_id] = {"status": "running", "stage": "preparing", "repo_url": None, "output_dir": None, "error": None}

    settings = load_settings()

    async def _run() -> None:
        build_dir = Path(tempfile.mkdtemp(prefix="hfh-build-"))
        try:
            await asyncio.to_thread(
                hfh_service.prepare_hfh_export,
                input_dir=input_dir, output_dir=build_dir, metadata=settings.HFH,
                version=version, image_timeout=timeout, overwrite=True, mirror_images=mirror_images,
            )
            _publish_tasks[task_id]["stage"] = "uploading"
            repo_url = await asyncio.to_thread(
                hfh_service.upload_to_huggingface, build_dir, repo_id=repo_id, token=token, private=private,
                mirror_images=mirror_images,
            )
            _publish_tasks[task_id]["stage"] = "releasing"
            # Tagging (the version becomes locked — see hfh.py's own
            # docstring) now happens as its own step, separate from
            # uploading, so a future cross-repo DOI populate step could run
            # in between the two — not wired in yet here (single-repo task).
            # Reads the actually-resolved version from build_dir's own
            # metadata.json (same source upload_to_huggingface itself
            # used) rather than trusting the raw `version` argument, which
            # is only a fallback — metadata.json's own version wins if set.
            build_meta = await asyncio.to_thread(product.read_metadata_json, build_dir)
            resolved_version = build_meta.get("version") or version
            await asyncio.to_thread(
                hfh_service.tag_release_on_huggingface, repo_id=repo_id, token=token, version=resolved_version,
            )
            await asyncio.to_thread(
                hfh_service.release_on_huggingface, repo_id=repo_id, token=token, dry_run=False, verify_only=False,
            )

            await asyncio.to_thread(copy_prepared_output_files, output_dir=build_dir, target_dir=output_dir)

            final_output_dir = str(output_dir)
            if output_mode == "passthrough":
                final_output_dir = str(input_dir)

            _publish_tasks[task_id] = {
                "status": "done", "stage": "done", "repo_url": repo_url, "output_dir": final_output_dir, "error": None,
            }
        except Exception as exc:
            _publish_tasks[task_id] = {
                "status": "error", "stage": _publish_tasks[task_id]["stage"],
                "repo_url": None, "output_dir": None, "error": str(exc),
            }
        finally:
            shutil.rmtree(build_dir, ignore_errors=True)

    asyncio.create_task(_run())
    return task_id


def get_publish_task_status(task_id: str) -> dict[str, Any] | None:
    return _publish_tasks.get(task_id)
