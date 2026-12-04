"""Publishing the same product to several repos in one go —
the web wizard's own version of "publish all", now with a cross-repo DOI
populate step wired in between uploading and locking (see
application/doi.py for the generic
cross-referencing logic).

Flow, for `repos` (an ORDERED list of already-configured
{"repo": "hfh"|"zenodo"|"b2share", ...} dicts — see RepoPublishConfig):

  1. Upload phase — prepare + upload every repo, ONE AFTER ANOTHER (each
     one hands the next its own core files — see _extract_chain_input and
     the own_output_mode paragraph below for exactly which copy of them —
     same chaining the wizard used to do itself before this module
     existed). Whichever repos provide their own DOI (PROVIDES_DOI —
     Zenodo/B2SHARE) already reserve it here, same as 'zenodo upload'/
     'b2share upload' on the CLI.
  2. Populate phase — populate() cross-references whatever
     DOI got reserved above into every OTHER repo's own CITATION.cff (as
     an alternate identifier, or as the primary one for HFH, which never
     has a DOI of its own — see primary_doi_source). Any repo whose files
     actually changed gets re-uploaded (same upload_to_X call as phase 1,
     reusing the same draft/deposition/repository).
  3. Lock phase — ZenodoService.release/B2ShareService.release/
     tag_release_on_huggingface+release_on_huggingface for every repo, in
     order — only now, once every cross-reference has already landed.

Between steps 2 and 3 — once the populate broadcast is over and no file
can change anymore — the product's own core files are copied into each
repo's user-configured output_dir (see _finalize_one/
copy_prepared_output), and right after that each repo's build
directory, chain input and downloaded copies are deleted (see
SessionFiles.discard_build_artifacts), plus the shared media cache once every repo
is finalized. Phase 3 only needs the small per-repo records kept in the
session's own metadata.json (see SessionFiles.capture_record/SessionFiles.lock_dir/
SessionFiles.read_hfh_version). The rest of the session is deleted once step 3 has
finished.

own_output_mode — each repo's OWN output_mode (RepoPublishConfig; the same
choice that, after phase 2, decides how its user-facing output_dir gets filled
— see _finalize_one) ALSO decides, right here in phase 1, what it hands the
NEXT repo in the chain (see _extract_chain_input, called from the per-repo
loop below):
  - "prepared" (the default) — the repo's own build_dir, as it stands
    right after its own upload (e.g. media.csv already rewritten to HFH
    URLs, in mirror mode) — unchanged from before this mode-awareness
    existed.
  - "passthrough" — forwards this repo's OWN input unchanged, with no
    extraction at all: this repo is treated as not having transformed
    anything worth handing forward.
This only matters for the INTERNAL chain.

GBIF is not like the other three: it never prepares or uploads any files of
its own — it only registers, in GBIF's Registry, a dataset whose CAMTRAP_DP
endpoint points at a URL where the Camtrap DP is already hosted elsewhere
(archive_url — typically another repo in the same `repos` list, once THAT
one has published its OWN phase 1, e.g. HFH's floating "main" branch, not
tagged yet at this point). Unlike the other three, though, it registers
EARLY: repo == "gbif" makes its one real Registry call (create-or-update the
dataset + its endpoint) during phase 1 itself (_upload_one), the moment its
own turn in the chain comes up — not phase 3 — precisely so that whatever
DOI GBIF auto-mints for it (most organizations don't get one — see
gbif.register_gbif_dataset) is already known in time for phase 2 below.
It's still excluded from doi_populate's own cross-referencing dict (it has
no CITATION.cff of its own to write into), so its DOI doesn't flow through
the generic multi-repo mechanism there — instead, right BEFORE
populate() runs (still phase 2, before ANY repo gets
tagged/released), a dedicated best-effort step reflects GBIF's own DOI into
HFH's build_dir CITATION.cff/README.md (same GBIFService.publish_doi_to_hfh
the CLI's manual "Sync DOI" section calls) and re-uploads just those files
to HFH's still-untagged "main". Deliberately BEFORE populate(), not after:
GBIF's DOI is always meant to be HFH's PRIMARY identifier, and
ProductExport.add_identifier only ever claims HFH's top-level
"doi" field for a value when none is set yet — going first is what lets
GBIF's DOI win that slot unconditionally, so whatever Zenodo/B2SHARE DOI
populate() cross-references into HFH moments later always lands as a
secondary "identifiers" entry instead, never displacing it. It also means
HFH's own tag, created moments later in phase 3, captures a commit that
already has GBIF's DOI cross-referenced into it, instead of tagging first
and patching main afterward (which would leave the tag stale relative to
main). This only happens when HFH is part of the same run; standalone GBIF
(or GBIF without HFH) skips it, same as before.

phase 3 (_lock_one) is then a no-op for GBIF — nothing left to register.
Instead, once every repo's own phase-3 lock+finalize has run (so HFH's tag,
if any, already exists), one last best-effort step re-points GBIF's
endpoint away from HFH's floating "main" branch to that tag's own
permanent URL (e.g. ".../resolve/main/..." -> ".../resolve/1.0/...") via a
SECOND call to gbif.register_gbif_dataset with the same dataset_key —
leaving GBIF pointed at main forever would mean a LATER v2 publish's own
phase-1 upload could silently change what THIS v1 GBIF dataset serves,
before v2 ever gets its own tag. Skipped the same way as the DOI-sync step
above when HFH isn't part of the run, or when archive_url doesn't look like
one of HFH's own resolve URLs (a manually-provided external archive).

Dry run (dry_run=True on start): every step above still
runs, EXCEPT the actual network upload/release calls to Zenodo/B2SHARE/HFH,
which are replaced by the made-up records of domain/plan.py — a synthetic record
(fake-but-well-formed DOI/PID) is written to disk instead of a real one, so
the populate phase's cross-referencing logic runs completely for real
against it. prepare_*_export (local file generation) and doi_populate.
populate() itself are never mocked — only the network boundary is.

Resumable sessions: every task's build directories (and the extra "chain"
directories fed from one repo into the next) live under a persistent
SessionsService.session_dir(task_id) directory instead of a throwaway
tempdir (possibly the SAME session an earlier fetch/preprocess phase
already created — see modules.sessions' own docs — when `task_id` is
passed into start), and a session.json manifest is
written there after every state change (see _write_session_manifest) —
deliberately EXCLUDING credentials (token/password: see SECRET_CFG_KEYS),
since resuming always requires the user to re-supply them. The whole
session_dir is only deleted once the task actually finishes successfully
(see _run's `finally`); on error, it's left on disk on purpose, so
resume can pick the task back up — already-downloaded
images (download_public_images already skips what's on disk) and
already-uploaded Zenodo/B2SHARE files (see ZenodoService.upload/
B2ShareService.upload, which skip whatever the reused deposition/draft
already lists) aren't redone, and any repo whose own "stage" is already
"done" is skipped entirely rather than re-run."""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from wildintel_publisher.modules.b2share.domain import record as b2share_record
from wildintel_publisher.modules.b2share.domain.ports import B2ShareService
from wildintel_publisher.modules.gbif.domain.ports import GBIFService
from wildintel_publisher.modules.hfh.domain import repository as hfh_repository
from wildintel_publisher.modules.hfh.domain.ports import HFHService
from wildintel_publisher.modules.products.domain.envelope import CAMTRAPDP, CHECKSUM_FILENAME, METADATA_FILENAME
from wildintel_publisher.modules.products.domain.homepage import hfh_repo_id_of
from wildintel_publisher.modules.products.domain.ports import ProductExport
from wildintel_publisher.modules.publishing.application.doi import DoiCrossing
from wildintel_publisher.modules.publishing.application.previous_version import PreviousVersionLookup
from wildintel_publisher.modules.publishing.application.session_files import SessionFiles
from wildintel_publisher.modules.publishing.domain.doi import RepoIdentifier
from wildintel_publisher.modules.publishing.domain.plan import (
    DEFAULT_TIMEOUT,
    FINALIZED_STAGES,
    RECORD_FILENAME_BY_REPO,
    SECRET_CFG_KEYS,
    UPLOADED_STAGES,
    archive_url_for_tag,
    default_primary_doi_source,
    dry_run_b2share_record,
    dry_run_hfh_url,
    dry_run_id,
    dry_run_zenodo_record,
    initial_repo_status,
    require_repo_allowed,
)
from wildintel_publisher.modules.publishing.domain.ports import PublicationFiles, PublishingConfig, PublishingService
from wildintel_publisher.modules.publishing.domain.previous import PreviousVersion, Repo
from wildintel_publisher.modules.reports.domain.ports import ReportsService
from wildintel_publisher.modules.sessions.domain.manifest import scrub_secrets
from wildintel_publisher.modules.sessions.domain.ports import SessionsService
from wildintel_publisher.modules.zenodo.domain import deposit as zenodo_deposit
from wildintel_publisher.modules.zenodo.domain.ports import ZenodoService

logger = logging.getLogger(__name__)


class _Cancelled(Exception):
    """The user pressed Stop; raised only where stopping leaves nothing half done."""


def _check_not_cancelled(task: dict) -> None:
    if task.get("cancel_requested"):
        raise _Cancelled


class PublishingUseCases(PublishingService):
    def __init__(
        self, *, hfh: HFHService, zenodo: ZenodoService, b2share: B2ShareService, gbif: GBIFService,
        sessions: SessionsService, reports: ReportsService, export: ProductExport, files: PublicationFiles,
        config: PublishingConfig, previous: PreviousVersionLookup, tasks: dict[str, dict[str, Any]],
        running: set[asyncio.Task],
    ) -> None:
        self._hfh, self._zenodo, self._b2share, self._gbif = hfh, zenodo, b2share, gbif
        self._sessions, self._reports, self._export, self._files = sessions, reports, export, files
        self._config, self._previous = config, previous
        # In memory: one process; the session on disk is what survives it.
        self._tasks, self._running = tasks, running
        self.session = SessionFiles(files, export)
        self._doi = DoiCrossing(files, export)

    # ── the rest of the contract ──

    def status(self, task_id: str) -> dict[str, Any] | None:
        return self._tasks.get(task_id)

    def cancel(self, task_id: str) -> bool:
        task = self._tasks.get(task_id)
        if task is None or task["status"] != "running":
            return False
        task["cancel_requested"] = True
        return True

    def unfinished_sessions(self) -> list[dict[str, Any]]:
        # Every phase's, not only publishing: a run that finishes removes its session, so what is left is going or was
        # interrupted.
        return self._sessions.list_sessions()

    def discard_session(self, task_id: str) -> None:
        self._sessions.discard_session(task_id)

    def collect_identifiers(self, outputs: dict[str, Path]) -> list[RepoIdentifier]:
        return self._doi.collect_identifiers(outputs)

    def populate(
        self, outputs: dict[str, Path], *, primary_doi_source: Optional[str] = None,
        checksums_paths: Optional[dict[str, Path]] = None,
    ) -> dict[str, bool]:
        return self._doi.populate(outputs, primary_doi_source=primary_doi_source, checksums_paths=checksums_paths)

    def find_previous_version(self, repo: Repo, identifier: str) -> PreviousVersion:
        return self._previous.lookup(repo, identifier)

    def keep_report(self, task: dict, *, input_dir: Path, dry_run: bool) -> None:
        # Best-effort: a report never breaks the publication it is about.
        try:
            try:
                metadata = self._export.metadata(input_dir)
            except RuntimeError:
                metadata = {}
            self._reports.save_publication(
                f"Publication of {metadata.get('title') or input_dir.name}", task["repos"], source_dir=str(input_dir),
                product_type=metadata.get("product_type"), dry_run=dry_run, error=task.get("error"),
            )
        except Exception:
            logger.warning("Could not make the publication report", exc_info=True)

    # ── starting ──

    def _default_primary_doi_source(self, input_dir: Path, repos: list[dict]) -> str | None:
        try:
            product_type = self._export.metadata(input_dir)["product_type"]
        except RuntimeError:
            return None
        return default_primary_doi_source(product_type, repos)

    def _launch(self, task_id: str, **run: Any) -> None:
        task = asyncio.create_task(self._run(task_id, settings=self._config.settings(), **run))
        self._running.add(task)
        task.add_done_callback(self._running.discard)

    def start(
        self, *, input_dir: Path, repos: list[dict], primary_doi_source: str | None, dry_run: bool = False,
        media_dir: Path | None = None, task_id: str | None = None,
    ) -> str:
        task_id = task_id or str(uuid.uuid4())
        primary_doi_source = primary_doi_source or self._default_primary_doi_source(input_dir, repos)
        self._tasks[task_id] = {
            "status": "running", "dry_run": dry_run, "repos": {cfg["repo"]: initial_repo_status() for cfg in repos},
        }
        self._launch(
            task_id, input_dir=input_dir, repos=repos, primary_doi_source=primary_doi_source, dry_run=dry_run,
            media_dir=media_dir, resume=False,
        )
        return task_id

    def resume(self, task_id: str, repos: list[dict]) -> str:
        manifest = self._sessions.read_manifest(task_id)
        if manifest is None or "repos" not in manifest:
            # No session, or one that never got to publishing.
            raise RuntimeError(f"No interrupted publish session found for task {task_id!r}.")
        original = [r["repo"] for r in manifest["repos"]]
        if [cfg["repo"] for cfg in repos] != original:
            raise RuntimeError(
                f"This session was for repos {original} — got {[cfg['repo'] for cfg in repos]}. Resume "
                "with the exact same repos, in the same order, as the original run."
            )
        repo_status = manifest["repo_status"]
        for status in repo_status.values():
            if status["status"] == "running":
                # It was going when the process died: done again, taking what is on disk and at the remote.
                status["status"] = "pending"
                status["error"] = None
        self._tasks[task_id] = {
            "status": "running", "dry_run": manifest["dry_run"], "created_at": manifest["created_at"], "repos": repo_status,
        }
        self._launch(
            task_id, input_dir=Path(manifest["input_dir"]), repos=repos,
            primary_doi_source=manifest.get("primary_doi_source"), dry_run=manifest["dry_run"],
            media_dir=Path(manifest["media_dir"]) if manifest.get("media_dir") else None, resume=True,
        )
        return task_id

    # ── the run ──

    async def _register_gbif(self, cfg: dict, *, input_dir: Path, repo_status: dict, dry_run: bool) -> None:
        """Creates or updates the GBIF Registry dataset for `cfg`, pointing its
        CAMTRAP_DP endpoint at whatever `cfg["archive_url"]` currently is — the
        ONE call this module ever needs for it, reused both in phase 1 (register
        early, against HFH's still-untagged "main") and again in the post-lock
        step (re-point at HFH's own tag — see the module's own docstring and
        _archive_url_for_tag). register_gbif_dataset's own dataset_key fallback
        (its own record file under `cfg["output_dir"]`) is what makes the second
        call update the SAME dataset rather than create a new one, even across a
        resume where `cfg["dataset_key"]` itself wasn't preserved."""
        if dry_run:
            dataset_key = cfg.get("dataset_key") or f"dry-run-{dry_run_id()}"
            environment = cfg.get("environment") or "sandbox"
            host = "www.gbif.org" if environment == "production" else "registry.gbif-test.org"
            repo_status["repo_url"] = f"https://{host}/dataset/{dataset_key}"
            return
        meta = await asyncio.to_thread(self._export.metadata, input_dir)
        if meta.get("product_type") != CAMTRAPDP:
            raise RuntimeError(
                f"GBIF only accepts Camtrap DP (biodiversity occurrence data) — {input_dir} is a "
                f"{meta.get('product_type')!r} product."
            )
        license_info = meta.get("license") or {}
        record = await asyncio.to_thread(
            self._gbif.register,
            cfg["archive_url"], Path(cfg["output_dir"]),
            environment=cfg.get("environment") or "sandbox",
            publishing_organization_key=cfg.get("publishing_organization_key"),
            installation_key=cfg.get("installation_key"),
            username=cfg.get("username"), password=cfg.get("password"),
            title=meta["title"], description=meta["description"],
            license_url=license_info.get("url") or "",
            registry_language=cfg.get("registry_language") or "eng",
            homepage=meta.get("homepage"),
            dataset_key=cfg.get("dataset_key") or None,
        )
        repo_status["repo_url"] = record.get("dataset_page_url")
        repo_status["doi"] = record.get("doi")

    def _detect_hfh_repo_id(self, input_dir: Path) -> str | None:
        """Same detection each PublishForm used to do live from the frontend
        (see camtrapdp_service.detect_hfh_repo_id) — now done server-side,
        right before a link-mode Zenodo/B2SHARE repo's own prepare/upload, from
        whichever directory is actually its input at that point in the chain."""
        try:
            meta = self._export.metadata(input_dir)
        except Exception:
            return None
        return hfh_repo_id_of(meta.get("homepage"))

    async def _upload_one(
        self,
        cfg: dict, *, input_dir: Path, build_dir: Path, settings, repo_status: dict, dry_run: bool,
        media_dir: Path | None = None, media_cache_dir: Path | None = None,
    ) -> None:
        """Phase 1 (and re-run as-is during phase 2 for a changed repo, minus
        the 'preparing' half — see _reupload_one): prepare + upload a single
        repo into its own build_dir.

        prepare_*_export always runs for real, dry_run or not — it's pure local
        file generation (no network), and it's what gives doi_populate() and the
        UI real files to work with. Only the actual network upload is
        swapped out for a simulated one in dry_run (see the made-up records of domain/plan.py).

        media_cache_dir (unlike media_dir, passed for EVERY repo, not just the
        first — see _run's own call site) is one shared cache under this same
        task's own session_dir: each media file only gets downloaded/copied
        from its real source once per session no matter how many repos publish
        it — see common.download_public_images's own docstring for the
        mechanics and why a later repo's own image-resizing step can't corrupt
        it."""
        repo = cfg["repo"]
        version = cfg.get("version")
        timeout = cfg.get("timeout") or DEFAULT_TIMEOUT

        # Best-effort: input_dir always carries a real metadata.json in
        # production (the wizard's earlier generate-metadata step guarantees
        # it) — skip the check rather than fail outright if it's ever missing/
        # unreadable, same graceful-degradation _detect_hfh_repo_id uses above
        # for a similar best-effort read.
        try:
            meta = await asyncio.to_thread(self._export.metadata, input_dir)
        except Exception:
            meta = None
        if meta is not None:
            require_repo_allowed(meta["product_type"], repo)

        if repo == "hfh":
            repo_status["stage"] = "preparing"
            await asyncio.to_thread(
                self._hfh.prepare, input_dir=input_dir, output_dir=build_dir, metadata=settings.HFH,
                version=version or hfh_repository.DEFAULT_VERSION, image_timeout=timeout, overwrite=True,
                mirror_images=cfg["mirror_images"], media_dir=media_dir, media_cache_dir=media_cache_dir,
            )
            repo_status["stage"] = "uploading"
            if dry_run:
                repo_status["repo_url"] = dry_run_hfh_url(cfg)
            else:
                repo_url = await asyncio.to_thread(
                    self._hfh.upload, build_dir, repo_id=cfg["repo_id"], token=cfg["token"],
                    private=cfg["private"], mirror_images=cfg["mirror_images"],
                )
                repo_status["repo_url"] = repo_url
            return

        if repo == "gbif":
            # Registers (or updates) early, against whatever archive_url was
            # configured (typically HFH's still-untagged "main") — see
            # _register_gbif and the module's own docstring for why.
            await self._register_gbif(cfg, input_dir=input_dir, repo_status=repo_status, dry_run=dry_run)
            return

        hfh_repo_id = cfg.get("hfh_repo_id")
        if hfh_repo_id is None and not cfg["mirror_images"]:
            hfh_repo_id = await asyncio.to_thread(self._detect_hfh_repo_id, input_dir)
            cfg["hfh_repo_id"] = hfh_repo_id  # remembered for phase 2's re-upload

        if repo == "zenodo":
            repo_status["stage"] = "preparing"
            max_zip_file = cfg.get("max_zip_file")
            await asyncio.to_thread(
                self._zenodo.prepare, input_dir=input_dir, output_dir=build_dir, metadata=settings.ZENODO,
                hfh_repo_id=hfh_repo_id, self_contained=cfg["mirror_images"],
                version=version or zenodo_deposit.DEFAULT_VERSION, image_timeout=timeout, overwrite=True,
                fit_archive_size=cfg.get("fit_archive_size", True),
                max_zip_bytes=round(max_zip_file * 1024 ** 3) if max_zip_file else None,
                min_image_edge=cfg.get("min_image_edge") or zenodo_deposit.DEFAULT_MIN_IMAGE_EDGE,
                media_dir=media_dir, media_cache_dir=media_cache_dir,
            )
            repo_status["stage"] = "uploading"
            if dry_run:
                record = dry_run_zenodo_record(cfg)
                self._files.write_json(build_dir / zenodo_deposit.RECORD_FILENAME, record)
            else:
                await asyncio.to_thread(
                    self._zenodo.upload, build_dir, token=cfg["token"], environment=cfg["environment"],
                    communities=cfg.get("communities"), hfh_repo_id=hfh_repo_id or cfg.get("related_hfh_repo_id"),
                    existing_deposition_id=cfg.get("existing_deposition_id"),
                )
        elif repo == "b2share":
            repo_status["stage"] = "preparing"
            max_zip_file = cfg.get("max_zip_file")
            await asyncio.to_thread(
                self._b2share.prepare, input_dir=input_dir, output_dir=build_dir, metadata=settings.B2SHARE,
                hfh_repo_id=hfh_repo_id, self_contained=cfg["mirror_images"],
                version=version or b2share_record.DEFAULT_VERSION, image_timeout=timeout, overwrite=True,
                fit_archive_size=cfg.get("fit_archive_size", True),
                max_zip_bytes=round(max_zip_file * 1024 ** 3) if max_zip_file else None,
                min_image_edge=cfg.get("min_image_edge") or b2share_record.DEFAULT_MIN_IMAGE_EDGE,
                media_dir=media_dir, media_cache_dir=media_cache_dir,
            )
            repo_status["stage"] = "uploading"
            if dry_run:
                record = dry_run_b2share_record(cfg)
                self._files.write_json(build_dir / b2share_record.RECORD_FILENAME, record)
            else:
                await asyncio.to_thread(
                    self._b2share.upload, build_dir, token=cfg["token"], environment=cfg["environment"],
                    community_id=cfg["community_id"], hfh_repo_id=hfh_repo_id or cfg.get("related_hfh_repo_id"),
                    existing_record_id=cfg.get("existing_record_id"),
                )

    async def _reupload_one(self, cfg: dict, *, build_dir: Path, dry_run: bool) -> None:
        """Phase 2: re-pushes a repo's already-uploaded files after populate()
        patched its CITATION.cff/README.md — reuses the same draft/deposition/
        repository (see each upload_to_X's own docstring: calling it again is
        safe and expected for exactly this).

        In dry_run there's no real destination to re-push to — the (already
        simulated) record file doesn't need to change just because populate()
        patched CITATION.cff, so this is a no-op."""
        if dry_run:
            return
        repo = cfg["repo"]
        if repo == "hfh":
            await asyncio.to_thread(
                self._hfh.upload, build_dir, repo_id=cfg["repo_id"], token=cfg["token"],
                private=cfg["private"], mirror_images=cfg["mirror_images"],
            )
        elif repo == "zenodo":
            await asyncio.to_thread(
                self._zenodo.upload, build_dir, token=cfg["token"], environment=cfg["environment"],
                communities=cfg.get("communities"), hfh_repo_id=cfg.get("hfh_repo_id") or cfg.get("related_hfh_repo_id"),
            )
        elif repo == "b2share":
            await asyncio.to_thread(
                self._b2share.upload, build_dir, token=cfg["token"], environment=cfg["environment"],
                community_id=cfg["community_id"], hfh_repo_id=cfg.get("hfh_repo_id") or cfg.get("related_hfh_repo_id"),
            )

    async def _lock_one(self, cfg: dict, *, session_dir: Path, build_dir: Path, repo_status: dict, dry_run: bool) -> None:
        """Phase 3: ZenodoService.release/B2ShareService.release, or
        tag_release_on_huggingface+release_on_huggingface for HFH. GBIF has
        nothing left to do here — it already registered back in phase 1 (see
        _register_gbif and the module's own docstring) — so repo == "gbif"
        is a no-op; re-pointing its endpoint at HFH's own tag, once one exists,
        happens as a separate best-effort step in _run, after every repo's own
        phase 3 has run.

        Never needs build_dir itself (by now possibly already deleted — see
        SessionFiles.discard_build_artifacts): Zenodo/B2SHARE release against
        SessionFiles.lock_dir's own small copy of their record, and the released
        record is then folded back into the session's metadata.json and
        copied into the user's output_dir, whose own copy (from _finalize_one,
        which ran before this) still says "published": false.

        In dry_run, Zenodo/B2SHARE just flip their own simulated record's
        "published" flag (same doi/pid reserved back in _upload_one — a real
        release never changes the identifier, just publishes it); HFH has
        nothing to tag/release for real, so repo_status is filled from the
        repo_url _dry_run_upload_hfh already set."""
        repo = cfg["repo"]
        repo_status["stage"] = "releasing"
        if repo in RECORD_FILENAME_BY_REPO:
            lock_dir = await asyncio.to_thread(self.session.lock_dir, cfg, session_dir=session_dir, build_dir=build_dir)
            record_path = lock_dir / RECORD_FILENAME_BY_REPO[repo]
        if repo == "hfh":
            if dry_run:
                return
            version = await asyncio.to_thread(self.session.read_hfh_version, build_dir, session_dir)
            await asyncio.to_thread(
                self._hfh.tag_release, repo_id=cfg["repo_id"], token=cfg["token"], version=version,
            )
            await asyncio.to_thread(
                self._hfh.release, repo_id=cfg["repo_id"], token=cfg["token"],
                dry_run=False, verify_only=False,
            )
        elif repo == "zenodo":
            if dry_run:
                record = self._files.read_json(record_path)
                record["published"] = True
                self._files.write_json(record_path, record)
            else:
                record = await asyncio.to_thread(self._zenodo.release, lock_dir, token=cfg["token"])
            repo_status["doi"] = record.get("doi")
            repo_status["repo_url"] = record.get("record_url")
        elif repo == "b2share":
            if dry_run:
                record = self._files.read_json(record_path)
                record["published"] = True
                self._files.write_json(record_path, record)
            else:
                record = await asyncio.to_thread(self._b2share.release, lock_dir, token=cfg["token"])
            repo_status["pid"] = record.get("pid")
            repo_status["repo_url"] = record.get("record_url")
        # repo == "gbif": nothing to do — see this function's own docstring.

        if repo in RECORD_FILENAME_BY_REPO:
            self.session.capture_record(session_dir, repo, lock_dir)
            if cfg.get("output_dir") and self._files.is_directory(Path(cfg["output_dir"])):
                self._files.copy(record_path, Path(cfg["output_dir"]) / record_path.name)

    async def _extract_chain_input(self, build_dir: Path, chain_dir: Path) -> Path:
        """The next repository never gets the previous one's build folder, which has its extras and may have the product's
        files only inside a zip: it gets the core files and metadata.json, taken out of it. `chain_dir` is inside the
        session, so that it survives a crash."""
        meta = await asyncio.to_thread(self._export.metadata, build_dir)
        await asyncio.to_thread(self._export.copy_core, build_dir, chain_dir, meta["product_type"])
        return chain_dir

    async def _get_checksums_for_populate(self, cfg: dict, *, session_dir: Path, build_dir: Path) -> Path:
        """The checksums-sha256.txt to update (see
        ProductExport.update_checksums) when populate()/sync_doi_to_hfh patch
        a repo's own CITATION.cff/README.md. Three tiers, in order: the
        session's own small cache (see _cache_checksums, written right after
        this repo's own upload); build_dir directly, if it's still around
        (true for every run today — nothing deletes it yet, see the module's
        own docstring); only then a fresh download from the real remote
        (reusing _download_repo_copy), for whenever build_dir eventually
        isn't an option either."""
        cached = self.session.checksums_cache(session_dir, cfg["repo"])
        if self._files.is_file(cached):
            return cached
        in_build_dir = build_dir / CHECKSUM_FILENAME
        if self._files.is_file(in_build_dir):
            return in_build_dir
        downloaded = await self._resolve_populate_file(
            cfg, session_dir=session_dir, build_dir=build_dir, filename=CHECKSUM_FILENAME,
        )
        if downloaded is None:
            raise RuntimeError(
                f"No checksums-sha256.txt found for {cfg['repo']!r} — neither cached, in its build_dir, "
                "nor in a fresh download from the real remote."
            )
        return downloaded

    async def _download_repo_copy(self, cfg: dict, *, session_dir: Path, build_dir: Path, target_dir: Path) -> None:
        """Downloads what THIS repo just uploaded back from the real remote,
        BEFORE it's ever locked/published — for a file populate() needs when
        neither build_dir nor the session's cache has it (see
        _resolve_populate_file).

        Reuses each repo's own record (see _read_repo_record — build_dir's own
        copy if still there, else the session's own canonical metadata.json)
        to know which remote deposition/record/repo to fetch. HFH has no
        separate draft/published state to worry about (its repo_id alone is
        enough — the files are already on its default branch, regardless of
        whether a tag exists yet); Zenodo's own get_deposition already works
        fine against a not-yet-published draft (same single endpoint, no
        separate flag — see
        test_zenodo_upload_resumes_by_skipping_files_the_deposition_already_has);
        B2SHARE's own published-record endpoint does NOT (a still-draft record
        isn't there yet), so this uses download_draft_files_from_b2share
        (the published record's own endpoint only serves published records)."""
        repo = cfg["repo"]
        if repo == "hfh":
            await asyncio.to_thread(
                self._hfh.download_repo, repo_id=cfg["repo_id"], token=cfg["token"], target_dir=target_dir,
            )
        elif repo == "zenodo":
            record = self.session.read_record(session_dir, repo, build_dir)
            await asyncio.to_thread(
                self._zenodo.download_files, environment=cfg["environment"],
                deposition_id=record["deposition_id"], token=cfg["token"], target_dir=target_dir,
            )
        elif repo == "b2share":
            record = self.session.read_record(session_dir, repo, build_dir)
            await asyncio.to_thread(
                self._b2share.download_draft_files, environment=cfg["environment"],
                record_id=record["record_id"], token=cfg["token"], target_dir=target_dir,
            )

    async def _resolve_populate_file(
        self,
        cfg: dict, *, session_dir: Path, build_dir: Path, filename: str, allow_download: bool = True,
    ) -> Path | None:
        """One file (CITATION.cff, README.md, or checksums-sha256.txt) needed
        to patch this repo's own citation — same three tiers as
        _get_checksums_for_populate's own docstring: the session's own small
        cache (see _cache_citation_and_readme/_cache_checksums), build_dir
        directly, or a fresh download from the real remote (reusing
        _download_repo_copy; shared across every file/tier that needs it this same run, so a
        prior call for a DIFFERENT file never triggers a second download).
        None if even the download doesn't have it (e.g. a repo whose export
        never included this file in the first place).

        `allow_download=False` skips straight to that None instead of
        attempting the download — for a file (README.md) that populate()/
        sync_doi_to_hfh already treat as optional (patched only if present,
        see ProductExport.set_readme_citation_url), a cache/build_dir miss just
        means this repo's export never produced one, not that it's missing
        and needs fetching back — unlike CITATION.cff/checksums-sha256.txt,
        which every repo always has and DOES warrant that last-resort
        round-trip."""
        cached = self.session.populate_cache(session_dir, cfg["repo"]) / filename
        if self._files.is_file(cached):
            return cached
        in_build_dir = build_dir / filename
        if self._files.is_file(in_build_dir):
            return in_build_dir
        if not allow_download:
            return None
        downloaded_dir = session_dir / f"{cfg['repo']}-download-fallback"
        if not self._files.is_file(downloaded_dir / filename):
            await self._download_repo_copy(cfg, session_dir=session_dir, build_dir=build_dir, target_dir=downloaded_dir)
        found = downloaded_dir / filename
        return found if self._files.is_file(found) else None

    async def _resolve_populate_dir(self, cfg: dict, *, session_dir: Path, build_dir: Path, allow_download: bool = True) -> Path:
        """Materializes a small, throwaway directory with just what
        populate()/GBIFService.publish_doi_to_hfh need to patch THIS
        repo's own CITATION.cff/README.md and cross-reference its own DOI (its
        own record file, if it provides one) — never the FULL build_dir
        (LICENSE, images/, the zip...), which neither of them ever touches
        anyway. Each file is resolved independently via
        _resolve_populate_file/_read_repo_record's own 3-tier fallback.

        `allow_download=False` (see the call site building `populate_dirs` for
        EVERY repo, not just the ones actually being patched — collect_
        identifiers still needs every DOI-providing repo's own record file
        represented there) skips CITATION.cff's own download-fallback tier for
        a repo that isn't a patch candidate to begin with — no point in a real
        remote round-trip just to obtain a copy of a file that would, at best,
        sit here unpatched. README.md never downloads regardless (see
        _resolve_populate_file's own docstring).

        Idempotent within the SAME run: if this repo's own populate_dir was
        already resolved (and, by the time this is called again, possibly
        already patched by an earlier step this same run — e.g. GBIF's own DOI
        sync into HFH, which happens before populate() itself,
        see the module's own docstring), it's reused as-is rather than
        re-resolved from cache/build_dir, which would silently discard that
        earlier patch."""
        repo = cfg["repo"]
        populate_dir = session_dir / f"{repo}-populate"
        if self._files.is_file(populate_dir / "CITATION.cff"):
            return populate_dir
        self._files.make_folder(populate_dir)
        for filename in ("CITATION.cff", "README.md"):
            source = await self._resolve_populate_file(
                cfg, session_dir=session_dir, build_dir=build_dir, filename=filename,
                allow_download=(allow_download if filename == "CITATION.cff" else False),
            )
            if source is not None:
                self._files.copy(source, populate_dir / filename)
        record_filename = RECORD_FILENAME_BY_REPO.get(repo)
        if record_filename:
            try:
                record = self.session.read_record(session_dir, repo, build_dir)
            except RuntimeError:
                record = None
            if record is not None:
                self._files.write_json(populate_dir / record_filename, record)
        return populate_dir

    async def _finalize_one(
        self,
        cfg: dict, *, session_dir: Path, build_dir: Path, previous_output_dir: str, dry_run: bool,
    ) -> str | None:
        """Copies the product's own core files (see each web service's own
        copy_prepared_output) into this repo's user-configured
        output_dir, then resolves output_mode — the same two choices each
        single-repo publish endpoint already offers, just computed here since
        chaining is now internal (see the module's own docstring).

        Runs right after phase 2 (populate + re-upload), BEFORE phase 3's
        lock — the files never change after that point (a release/tag only
        publishes what's already there), so waiting for the lock bought
        nothing, and doing it now is what lets build_dir stop being needed
        by the time phase 3 starts."""
        repo = cfg["repo"]
        if not cfg.get("output_dir"):
            # The last stage of the pipe: nothing comes after it, so it hands nothing on (see
            # routers.publish._drop_the_last_output).
            return None
        output_dir = Path(cfg["output_dir"])
        output_mode = cfg.get("output_mode", "prepared")

        if repo == "gbif":
            # register_gbif_dataset already wrote gbif_linked_dataset_record.json
            # straight into output_dir itself (see _register_gbif) — there's no
            # build_dir content to copy, and no "passthrough" choice
            # that would mean anything for a repo that never hosts a copy.
            return str(output_dir)

        if repo == "hfh":
            await asyncio.to_thread(self._hfh.copy_prepared_output, output_dir=build_dir, target_dir=output_dir)
        elif repo == "zenodo":
            await asyncio.to_thread(self._zenodo.copy_prepared_output, output_dir=build_dir, target_dir=output_dir)
        elif repo == "b2share":
            await asyncio.to_thread(self._b2share.copy_prepared_output, output_dir=build_dir, target_dir=output_dir)

        if output_mode == "passthrough":
            return previous_output_dir
        return str(output_dir)

    def _write_session_manifest(
        self,
        task_id: str, *, repos: list[dict], primary_doi_source: str | None,
        dry_run: bool, input_dir: Path, media_dir: Path | None, created_at: str,
        build_dirs: dict[str, Path], input_dirs: dict[str, Path],
    ) -> None:
        """Persists everything needed to resume this task after a crash/restart
        or a backend restart — see resume. Written after every
        state change in _run so a session_dir left behind by an interrupted task
        is never more than one step stale.

        Merges into whatever's already on disk (see SessionsService's own
        docstring) rather than overwriting it wholesale — a session that
        reached this point via a prior fetch/preprocess phase (see
        self._sessions.write_fetch_phase/write_preprocessing_phase) keeps its
        own "fetch"/"preprocessing"/"product_type"/"source_type" sections
        alongside these publish-phase fields, whose own shape is unchanged from
        before this module started sharing SessionsService with those phases."""
        task = self._tasks[task_id]
        existing = self._sessions.read_manifest(task_id) or {}
        manifest = {
            **existing,
            "task_id": task_id,
            "created_at": created_at,
            "phase": "done" if task["status"] == "done" else "publishing",
            "status": task["status"],
            "error": task.get("error"),
            "dry_run": dry_run,
            "primary_doi_source": primary_doi_source,
            "input_dir": str(input_dir),
            "media_dir": str(media_dir) if media_dir else None,
            "repos": [scrub_secrets(cfg, SECRET_CFG_KEYS) for cfg in repos],
            "repo_status": task["repos"],
            "build_dirs": {repo: str(d) for repo, d in build_dirs.items()},
            "input_dirs": {repo: str(d) for repo, d in input_dirs.items()},
        }
        self._sessions.write_manifest(task_id, manifest)

    async def _run(
        self,
        task_id: str, *, input_dir: Path, repos: list[dict], primary_doi_source: str | None,
        dry_run: bool, media_dir: Path | None, settings, resume: bool,
    ) -> None:
        task = self._tasks[task_id]
        session_dir = self._sessions.session_dir(task_id)
        self._files.make_folder(session_dir)
        self.session.seed_metadata(session_dir, input_dir)
        # A fresh start() call reusing a task_id an earlier
        # fetch/preprocess phase already created (see SessionsService) has
        # nothing in `task` (a brand new in-memory dict) yet, but the manifest
        # on disk already knows when the whole session really began — prefer
        # that over "now" so created_at reflects the session's actual start,
        # not just whenever publishing happened to begin.
        created_at = task.get("created_at") or (self._sessions.read_manifest(task_id) or {}).get("created_at") \
            or datetime.now(timezone.utc).isoformat()
        task["created_at"] = created_at

        build_dirs: dict[str, Path] = {}
        # Each repo's own input_dir, as of its OWN turn in the chain — GBIF's is
        # what matters most, since its build_dir is never populated (see
        # _upload_one) and _lock_one falls back to reading metadata.json from
        # here instead; a repo publishing in mirror mode ahead of it (e.g. HFH)
        # may have just updated metadata.json's own "homepage" (see
        # product.write_homepage), and that update only reaches this dict's
        # entry, never the very first input_dir. On resume, a repo whose own
        # upload turn already finished (stage "uploaded"/"done") is restored
        # from the persisted manifest below instead of being recomputed.
        input_dirs: dict[str, Path] = {}

        if resume:
            manifest = self._sessions.read_manifest(task_id) or {}
            for repo, path_str in manifest.get("build_dirs", {}).items():
                path = Path(path_str)
                if self._files.is_directory(path):
                    build_dirs[repo] = path
            # Unlike build_dirs (a session_dir subdirectory this module fully
            # owns), an input_dir may be a repo's own upstream input — trusted
            # as-is, with no existence check, same as a fresh (non-resumed) run
            # never checks the task's own original input_dir either.
            for repo, path_str in manifest.get("input_dirs", {}).items():
                input_dirs[repo] = Path(path_str)

        def _persist() -> None:
            self._write_session_manifest(
                task_id, repos=repos, primary_doi_source=primary_doi_source,
                dry_run=dry_run, input_dir=input_dir, media_dir=media_dir, created_at=created_at,
                build_dirs=build_dirs, input_dirs=input_dirs,
            )

        try:

            # Zenodo/B2SHARE records link back to the Hugging Face Hub dataset
            # published in the same run (their related_identifiers) — what lets
            # a later "new version" lookup find it from them (see
            # previous_version_service). Only upload_to_X's own related
            # identifier uses it: prepare's own hfh_repo_id (Link mode's media
            # rewrite) is left alone.
            hfh_repo_in_run = next((c.get("repo_id") for c in repos if c["repo"] == "hfh"), None)
            for cfg in repos:
                if cfg["repo"] in ("zenodo", "b2share") and hfh_repo_in_run:
                    cfg["related_hfh_repo_id"] = hfh_repo_in_run

            current_input_dir = input_dir
            for i, cfg in enumerate(repos):
                repo = cfg["repo"]
                repo_status = task["repos"][repo]
                _check_not_cancelled(task)

                if repo_status.get("stage") in UPLOADED_STAGES:
                    # Its build_dir (and, if it fed the next repo in the chain,
                    # chain-after-<repo>) survive on disk, untouched — reuse the
                    # already-extracted chain output instead of re-preparing it.
                    if i < len(repos) - 1 and repo != "gbif":
                        chain_dir = session_dir / f"chain-after-{repo}"
                        if self._files.is_directory(chain_dir):
                            current_input_dir = chain_dir
                    continue

                repo_status["status"] = "running"
                input_dirs[repo] = current_input_dir
                build_dir = build_dirs.get(repo) or (session_dir / f"{repo}-build")
                self._files.make_folder(build_dir)
                build_dirs[repo] = build_dir
                _persist()
                await self._upload_one(
                    cfg, input_dir=current_input_dir, build_dir=build_dir, settings=settings,
                    repo_status=repo_status, dry_run=dry_run,
                    # media_dir only makes sense for the FIRST repo: from the
                    # second one onward, current_input_dir is the previous
                    # repo's own build_dir, which already has any local
                    # media mirrored into it if applicable (see
                    # _extract_chain_input below).
                    media_dir=media_dir if i == 0 else None,
                    # Unlike media_dir, shared by EVERY repo — each media file
                    # then only gets downloaded/copied from its real source once
                    # per session, regardless of how many repos mirror it (see
                    # _upload_one's own docstring).
                    media_cache_dir=session_dir / "media-cache",
                )
                repo_status["stage"] = "uploaded"
                self.session.capture_metadata(session_dir, build_dir)
                self.session.capture_record(session_dir, repo, build_dir)
                self.session.cache_checksums(session_dir, repo, build_dir)
                self.session.cache_citation_and_readme(session_dir, repo, build_dir)
                if repo == "gbif" and self._files.is_file(current_input_dir / METADATA_FILENAME):
                    # Its input_dir is usually the previous repo's
                    # chain-after-<repo>, deleted after phase 2 (see
                    # SessionFiles.discard_build_artifacts) — the post-lock re-point step
                    # still needs this exact metadata.json.
                    gbif_meta_dir = session_dir / "gbif-input"
                    self._files.copy(current_input_dir / METADATA_FILENAME, gbif_meta_dir / METADATA_FILENAME)
                _persist()
                # GBIF never transforms the product (see _upload_one) — the
                # next repo in the chain keeps whatever input the CURRENT one
                # got, rather than trying to extract core files out of GBIF's
                # own (empty) build_dir.
                if i < len(repos) - 1 and repo != "gbif":
                    output_mode = cfg.get("output_mode", "prepared")
                    if output_mode == "passthrough":
                        # Forward this repo's OWN input unchanged, same as its
                        # own output_dir would (see _finalize_one) — no
                        # transformation of any kind applied, so there's
                        # nothing new to extract; current_input_dir is left as
                        # it already was for this repo's own turn.
                        pass
                    else:
                        chain_dir = session_dir / f"chain-after-{repo}"
                        current_input_dir = await self._extract_chain_input(build_dir, chain_dir)

            # Phase 2 already ran to completion before an earlier interruption
            # iff any repo got as far as finalizing — and by then some
            # build_dirs may be gone already (see SessionFiles.discard_build_artifacts),
            # so it must not run again.
            populate_done = any(
                task["repos"][c["repo"]].get("stage") in {"finalizing"} | FINALIZED_STAGES for c in repos
            )
            if not populate_done:
                if not dry_run:
                    gbif_status = task["repos"].get("gbif")
                    hfh_cfg = next((c for c in repos if c["repo"] == "hfh"), None)
                    if (
                        gbif_status and gbif_status.get("doi") and hfh_cfg is not None
                        and gbif_status.get("doi_synced_to_hfh") is None
                    ):
                        # BEFORE populate() below, on purpose: this is
                        # what makes GBIF's own DOI claim HFH's top-level "doi"
                        # field FIRST — patch_citation_with_identifier only ever
                        # writes a NEW value there when none is set yet (or it
                        # already matches), so whatever Zenodo/B2SHARE DOI populate()
                        # cross-references into HFH right after this always lands as
                        # a secondary "identifiers" entry instead, never displacing
                        # GBIF's. Also still BEFORE HFH's own tag (phase 3, below):
                        # patches build_dirs["hfh"] and re-uploads straight to HFH's
                        # still-untagged "main", so the tag about to be created
                        # captures a commit that already has GBIF's DOI
                        # cross-referenced into it, instead of tagging first and
                        # leaving the tag stale once main moves on afterward.
                        gbif_cfg = next(c for c in repos if c["repo"] == "gbif")
                        try:
                            # A small, resolved copy (see _resolve_populate_dir) —
                            # not build_dirs["hfh"] directly, since it might not
                            # have CITATION.cff/README.md physically present
                            # anymore by the time this runs. Reused as-is (not
                            # re-resolved) by the populate_dirs built further
                            # below, so THIS patch survives into that later step.
                            hfh_populate_dir = await self._resolve_populate_dir(
                                hfh_cfg, session_dir=session_dir, build_dir=build_dirs["hfh"],
                            )
                            hfh_checksums_path = await self._get_checksums_for_populate(
                                hfh_cfg, session_dir=session_dir, build_dir=build_dirs["hfh"],
                            )
                            await asyncio.to_thread(
                                self._gbif.publish_doi_to_hfh,
                                gbif_output_dir=Path(gbif_cfg["output_dir"]),
                                hfh_output_dir=hfh_populate_dir,
                                hfh_repo_id=hfh_cfg["repo_id"], hfh_token=hfh_cfg["token"],
                                checksums_path=hfh_checksums_path,
                            )
                            # So _finalize_one's own later "prepared" copy (still
                            # read straight from build_dir) reflects this patch too
                            # — sync_doi_to_hfh only ever wrote to hfh_populate_dir.
                            self.session.copy_patches_back(hfh_populate_dir, hfh_checksums_path, build_dirs["hfh"])
                            gbif_status["doi_synced_to_hfh"] = True
                        except Exception:
                            # Best-effort — the manual "Sync DOI" section is
                            # still there for the user to retry by hand.
                            gbif_status["doi_synced_to_hfh"] = False
                        _persist()

                # GBIF has no CITATION.cff of its own to cross-reference DOIs
                # into (and isn't otherwise integrated into this generic mechanism
                # yet) — excluded here so populate() (which only
                # knows about hfh/zenodo/b2share) never sees it. Its own DOI, when
                # it has one, was already reflected into HFH's CITATION.cff just
                # above, AS THE PRIMARY — any Zenodo/B2SHARE DOI cross-referenced
                # below only ever lands as a secondary "identifiers" entry there,
                # never overwriting it (see the block above's own comment).
                doi_dirs = {repo: d for repo, d in build_dirs.items() if repo != "gbif"}
                # The starting point for each repo's own checksums-sha256.txt
                # update (see _get_checksums_for_populate) — resolved (and, on a
                # cache/build_dir miss, downloaded) ONLY for a repo populate() will
                # actually try to patch: some OTHER repo's identifier to
                # cross-reference (same "is there anything to add" check it does
                # internally) AND an own CITATION.cff that actually exists (same
                # early-return guard ProductExport.add_identifier itself
                # uses) — so neither a single-repo run (nothing to cross-reference)
                # nor a repo whose export was never really prepared ever triggers a
                # needless resolution/download.
                identifiers = self.collect_identifiers(doi_dirs)
                repos_with_candidates = {
                    repo for repo, d in doi_dirs.items()
                    if any(i.repo != repo for i in identifiers) and self._files.is_file(d / "CITATION.cff")
                }
                checksums_paths = {
                    cfg["repo"]: await self._get_checksums_for_populate(cfg, session_dir=session_dir, build_dir=doi_dirs[cfg["repo"]])
                    for cfg in repos if cfg["repo"] in repos_with_candidates
                }
                # A small, independently-resolved copy per repo (see
                # _resolve_populate_dir) — NOT doi_dirs (raw build_dir) directly,
                # since it might not have CITATION.cff/README.md physically
                # present anymore by the time this runs. EVERY repo in doi_dirs
                # gets one here (not just repos_with_candidates): populate()'s own
                # collect_identifiers(populate_dirs) needs each DOI-providing
                # repo's own record file represented too, even one that isn't
                # itself a patch candidate (e.g. it has no CITATION.cff of its
                # own yet) — only download its CITATION.cff when it IS one (no
                # point in a real remote round-trip otherwise). Reuses HFH's own,
                # if the GBIF-DOI-sync step above already resolved (and patched)
                # it — see that function's own docstring on why re-resolving
                # would silently discard that earlier patch.
                populate_dirs = {
                    cfg["repo"]: await self._resolve_populate_dir(
                        cfg, session_dir=session_dir, build_dir=doi_dirs[cfg["repo"]],
                        allow_download=cfg["repo"] in repos_with_candidates,
                    )
                    for cfg in repos if cfg["repo"] in doi_dirs
                }
                changed = await asyncio.to_thread(
                    self.populate, populate_dirs, primary_doi_source=primary_doi_source, checksums_paths=checksums_paths,
                )
                for cfg in repos:
                    repo = cfg["repo"]
                    if changed.get(repo) and task["repos"][repo].get("stage") != "done":
                        # populate() patched populate_dirs[repo], not build_dir
                        # directly — copy those patches back before re-uploading,
                        # since _reupload_one still re-uploads the WHOLE build_dir
                        # today (see _copy_populate_patches_back's own docstring).
                        self.session.copy_patches_back(populate_dirs[repo], checksums_paths[repo], build_dirs[repo])
                        await self._reupload_one(cfg, build_dir=build_dirs[repo], dry_run=dry_run)
                _persist()

            # Finalize (fill each repo's user-facing output_dir) right after
            # the populate broadcast, BEFORE any lock — see _finalize_one's own
            # docstring on why the files can't change past this point anyway.
            _check_not_cancelled(task)
            previous_output_dir = str(input_dir)
            for cfg in repos:
                repo = cfg["repo"]
                repo_status = task["repos"][repo]
                if repo_status.get("stage") in FINALIZED_STAGES:
                    # Already finalized before an earlier interruption — its
                    # output_dir already has the final files.
                    if repo_status.get("output_dir"):
                        previous_output_dir = repo_status["output_dir"]
                    continue
                repo_status["stage"] = "finalizing"
                final_output_dir = await self._finalize_one(
                    cfg, session_dir=session_dir, build_dir=build_dirs[repo],
                    previous_output_dir=previous_output_dir, dry_run=dry_run,
                )
                repo_status["output_dir"] = final_output_dir
                repo_status["stage"] = "finalized"
                previous_output_dir = final_output_dir or previous_output_dir
                self.session.discard_build_artifacts(session_dir, repo, build_dirs.pop(repo, None))
                _persist()
            # Shared by every repo's own mirroring (see _upload_one) — nothing
            # past this point uploads anything anymore.
            self._files.remove_tree(session_dir / "media-cache")

            for cfg in repos:
                repo = cfg["repo"]
                repo_status = task["repos"][repo]
                if repo_status.get("stage") == "done":
                    continue
                _check_not_cancelled(task)
                await self._lock_one(
                    cfg, session_dir=session_dir, build_dir=build_dirs.get(repo) or session_dir / f"{repo}-build",
                    repo_status=repo_status, dry_run=dry_run,
                )
                repo_status["status"] = "done"
                repo_status["stage"] = "done"
                _persist()

            if not dry_run:
                gbif_cfg = next((c for c in repos if c["repo"] == "gbif"), None)
                gbif_status = task["repos"].get("gbif")
                hfh_cfg = next((c for c in repos if c["repo"] == "hfh"), None)
                if (
                    gbif_cfg is not None and gbif_status is not None and hfh_cfg is not None
                    and gbif_status.get("archive_repointed_to_tag") is None
                ):
                    # AFTER HFH's own tag (just created above) — re-points
                    # GBIF's endpoint away from HFH's floating "main" branch to
                    # that tag's own permanent URL, via a second call to the
                    # same register_gbif_dataset (matched to the SAME dataset
                    # by its own dataset_key fallback — see _register_gbif).
                    try:
                        version = await asyncio.to_thread(
                            self.session.read_hfh_version, build_dirs.get("hfh") or session_dir / "hfh-build", session_dir,
                        )
                        tag_archive_url = archive_url_for_tag(gbif_cfg["archive_url"], version)
                        gbif_meta_dir = session_dir / "gbif-input"
                        if tag_archive_url is None:
                            # Not one of HFH's own resolve URLs (a manually
                            # provided external archive) — nothing to re-point.
                            gbif_status["archive_repointed_to_tag"] = False
                        else:
                            await self._register_gbif(
                                {**gbif_cfg, "archive_url": tag_archive_url},
                                input_dir=gbif_meta_dir if self._files.is_directory(gbif_meta_dir) else input_dirs["gbif"],
                                repo_status=gbif_status, dry_run=False,
                            )
                            gbif_status["archive_repointed_to_tag"] = True
                    except Exception:
                        # Best-effort — GBIF's dataset still resolves fine
                        # against "main" in the meantime; nothing else depends
                        # on this having succeeded.
                        gbif_status["archive_repointed_to_tag"] = False
                    _persist()

            task["status"] = "done"
        except _Cancelled:
            task["status"] = "cancelled"
            # Whatever was mid-flight goes back to waiting; its stage stays, so a resume continues from there.
            for repo_status in task["repos"].values():
                if repo_status["status"] == "running":
                    repo_status["status"] = "pending"
            _persist()
        except Exception as exc:
            task["status"] = "error"
            task["error"] = str(exc)
            for repo, repo_status in task["repos"].items():
                if repo_status["status"] == "running":
                    repo_status["status"] = "error"
                    repo_status["error"] = str(exc)
            _persist()
        finally:
            if task["status"] in ("done", "error", "cancelled"):
                task["finished_at"] = datetime.now(timezone.utc).isoformat()
            if task["status"] in ("done", "error"):
                self.keep_report(task, input_dir=input_dir, dry_run=dry_run)
            # Only a fully successful task deletes its own session — an
            # interrupted one stays on disk on purpose, for resume.
            if task["status"] == "done":
                self._files.remove_tree(session_dir)
