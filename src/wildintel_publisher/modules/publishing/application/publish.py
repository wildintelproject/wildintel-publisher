"""Publishing a product to several repositories in one run: the contract of publishing (PublishingUseCases).

A run goes through three phases, each in its own file:

1. `uploading.py`: every repository prepares and uploads its files, in order.
2. `crossing.py`: each one cites the DOIs the others reserved, and is uploaded again if that changed it.
3. `closing.py`: the output folders are filled and everything is released. Nothing is released before this.

`repositories.py` says what each repository does in those phases. A run keeps its state in the folder of a session
(`session_files.py`), without secrets, which is removed only when it finishes: one that failed, was stopped or lost its
process can be resumed, and nothing already uploaded or released is done again. In a dry run everything happens but the
calls that publish."""
from __future__ import annotations

import asyncio
import threading
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from wildintel_publisher.modules.repositories.b2share.domain.ports import B2ShareService
from wildintel_publisher.modules.repositories.gbif.domain.ports import GBIFService
from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHService
from wildintel_publisher.modules.products.domain.ports import ProductExport
from wildintel_publisher.modules.publications.domain.ports import PublicationsService
from wildintel_publisher.modules.publishing.application.closing import Closing
from wildintel_publisher.modules.publishing.application.configuration import RepositoryConfiguration
from wildintel_publisher.modules.publishing.application.copies import Copies
from wildintel_publisher.modules.publishing.application.crossing import Crossing
from wildintel_publisher.modules.publishing.application.doi import DoiCrossing
from wildintel_publisher.modules.publishing.application.job import Cancelled, Job
from wildintel_publisher.modules.publishing.application.previous_version import PreviousVersionLookup
from wildintel_publisher.modules.publishing.application.repositories import B2ShareSteps, GbifSteps, HfhSteps, ZenodoSteps
from wildintel_publisher.modules.publishing.application.session_files import SessionFiles
from wildintel_publisher.modules.publishing.application.uploading import Uploading
from wildintel_publisher.modules.publishing.domain.doi import RepoIdentifier
from wildintel_publisher.modules.publishing.domain.plan import SECRET_CFG_KEYS, default_primary_doi_source, initial_repo_status, require_order
from wildintel_publisher.modules.publishing.domain.ports import (
    PublicationFiles,
    PublishingConfig,
    PublishingService,
    RunSettings,
)
from wildintel_publisher.modules.publishing.domain.previous import PreviousVersion, Repo
from wildintel_publisher.modules.reports.domain.ports import ReportsService
from wildintel_publisher.modules.sessions.domain.manifest import scrub_secrets
from wildintel_publisher.modules.sessions.domain.ports import SessionsService
from wildintel_publisher.modules.repositories.zenodo.domain.ports import ZenodoService
from wildintel_publisher.shared.errors import AlreadyRunning, InvalidRequest, NotPrepared
from wildintel_publisher.shared import background

logger = logging.getLogger(__name__)


class PublishingUseCases(PublishingService):
    """Publishing over the services of each repository. See ``PublishingService``."""

    def __init__(
        self, *, hfh: HFHService, zenodo: ZenodoService, b2share: B2ShareService, gbif: GBIFService,
        sessions: SessionsService, reports: ReportsService, export: ProductExport, files: PublicationFiles,
        config: PublishingConfig, previous: PreviousVersionLookup, tasks: dict[str, dict[str, Any]],
        running: set[threading.Thread], publications: PublicationsService,
    ) -> None:
        """Puts the phases together.

        Args:
            hfh: Hugging Face Hub.
            zenodo: Zenodo.
            b2share: B2SHARE.
            gbif: GBIF.
            sessions: The sessions.
            reports: The reports.
            export: The files of an export.
            files: The folders of a run.
            config: The settings.
            previous: Finds earlier versions.
            tasks: The state of every run, in the memory of the process; the session on disk is what survives it.
            running: The runs going on, held so that they are not collected before they end.
            publications: The record of what is published.
        """
        self._publications = publications
        self._sessions, self._reports, self._export, self._files = sessions, reports, export, files
        self._config, self._previous = config, previous
        self._tasks, self._running = tasks, running
        self.session = SessionFiles(files, export)
        self._configuration = RepositoryConfiguration(
            hfh=hfh, zenodo=zenodo, b2share=b2share, gbif=gbif, export=export, config=config,
        )
        self._doi = DoiCrossing(files, export)
        gbif_steps = GbifSteps(gbif, export)
        steps = {
            "hfh": HfhSteps(hfh, self.session),
            "zenodo": ZenodoSteps(zenodo, self.session, files, export),
            "b2share": B2ShareSteps(b2share, self.session, files, export),
            "gbif": gbif_steps,
        }
        self.copies = Copies(files, export, self.session, steps)
        self._uploading = Uploading(files=files, export=export, session=self.session, copies=self.copies, steps=steps)
        self._crossing = Crossing(
            gbif=gbif, files=files, session=self.session, copies=self.copies, doi=self._doi, steps=steps,
        )
        self.closing = Closing(files=files, session=self.session, steps=steps, gbif=gbif_steps)

    # ── the rest of the contract ──

    def prepare_repos(
        self, repos: list[dict], *, version: str | None, timeout: int | None, dry_run: bool, input_dir: Path | None,
    ) -> list[dict]:
        """See ``PublishingService.prepare_repos``.

        The last repository of a YOLO dataset gets no output folder.
        """
        require_order([cfg["repo"] for cfg in repos])
        completed = [
            self._configuration.complete(cfg, version=version, timeout=timeout, dry_run=dry_run) for cfg in repos
        ]
        if input_dir is not None:
            self._configuration.drop_the_last_output(completed, input_dir)
        return completed

    def status(self, task_id: str) -> dict[str, Any] | None:
        """See ``PublishingService.status``."""
        task = self._tasks.get(task_id)
        if task is None:
            return None
        # A copy, taken before asking for the thread: what is answered cannot turn into "done" while it is being sent. How it
        # ended is said once the session is closed and released, so that asking again straight away is possible.
        task = dict(task)
        if task["status"] != "running" and background.going(self._running, task_id):
            task["status"] = "running"
        return task

    def cancel(self, task_id: str) -> bool:
        """See ``PublishingService.cancel``."""
        task = self._tasks.get(task_id)
        if task is None or task["status"] != "running":
            return False
        task["cancel_requested"] = True
        return True

    def unfinished_sessions(self) -> list[dict[str, Any]]:
        # Every phase's, not only publishing: a run that finishes removes its session, so what is left is going or was
        # interrupted.
        """See ``PublishingService.unfinished_sessions``."""
        return self._sessions.list_sessions()

    def discard_session(self, task_id: str) -> None:
        """See ``PublishingService.discard_session``."""
        self._refuse_if_running(task_id)
        self._sessions.discard_session(task_id)

    def collect_identifiers(self, outputs: dict[str, Path]) -> list[RepoIdentifier]:
        """See ``PublishingService.collect_identifiers``."""
        return self._doi.collect_identifiers(outputs)

    def populate(
        self, outputs: dict[str, Path], *, primary_doi_source: Optional[str] = None,
        checksums_paths: Optional[dict[str, Path]] = None,
    ) -> dict[str, bool]:
        """See ``PublishingService.populate``."""
        return self._doi.populate(outputs, primary_doi_source=primary_doi_source, checksums_paths=checksums_paths)

    def find_previous_version(self, repo: Repo, identifier: str) -> PreviousVersion:
        """See ``PublishingService.find_previous_version``."""
        return self._previous.lookup(repo, identifier)

    def keep_report(self, task: dict, *, input_dir: Path, dry_run: bool) -> None:
        # Best-effort: a report never breaks the publication it is about.
        """See ``PublishingService.keep_report``."""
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

    def _keep_record(
        self, task_id: str, task: dict, *, input_dir: Path, repos: list[dict], primary_doi_source: str | None,
    ) -> None:
        """Writes what the run released in the record of publications.

        A failure does not change how the run ended, as what is published stays so: it is told in ``record_error``.

        Args:
            task_id: The run, and its session.
            task: Its state.
            input_dir: The product.
            repos: The configurations.
            primary_doi_source: The main DOI.
        """
        try:
            task["record_id"] = self._publications.record_publication(
                task_id, input_dir, [scrub_secrets(cfg, SECRET_CFG_KEYS) for cfg in repos], task["repos"],
                version=repos[0].get("version") if repos else None, primary_doi_source=primary_doi_source,
            )
        except Exception as exc:
            logger.warning("Could not write the record of the publication", exc_info=True)
            task["record_error"] = str(exc)

    # ── starting ──

    def _product_type(self, input_dir: Path) -> str | None:
        """The type of a product.

        Args:
            input_dir: The product.

        Returns:
            It, or None without metadata.
        """
        try:
            return self._export.metadata(input_dir)["product_type"]
        except RuntimeError:
            return None

    def _default_primary_doi_source(self, input_dir: Path, repos: list[dict]) -> str | None:
        """The main DOI when none was chosen.

        Args:
            input_dir: The product.
            repos: The configurations.

        Returns:
            See ``default_primary_doi_source``; None without metadata.
        """
        product_type = self._product_type(input_dir)
        return default_primary_doi_source(product_type, repos) if product_type else None

    def _refuse_if_running(self, task_id: str) -> None:
        """Stops a run that is going from being started again or discarded: its files and session are in use.

        It only knows of the runs of this process; those of another are stopped by the claim on the session. Nothing is awaited between
        asking and marking the run as going.

        Args:
            task_id: The run, and its session.

        Raises:
            AlreadyRunning: it is going.
        """
        if self._tasks.get(task_id, {}).get("status") == "running":
            raise AlreadyRunning("This publication is already running — wait for it to finish, or stop it first.")

    def _launch(self, task_id: str, state: dict, release: Callable[[], None], **run: Any) -> None:
        """Marks a run as going and starts it in the background, with the settings as they are now.

        If it cannot be started, the task is left as it was.

        Args:
            task_id: The run, and its session.
            state: Its status, as it starts.
            release: Releases the claim on the session; called when the run ends.
            **run: Passed to ``_run``.
        """
        previous = self._tasks.get(task_id)
        coroutine = None
        try:
            self._tasks[task_id] = state
            coroutine = self._run_claimed(task_id, release, settings=self._config.run_settings(), **run)
            background.start(coroutine, self._running, name=task_id)
        except BaseException:
            if coroutine is not None:
                coroutine.close()
            if previous is None:
                self._tasks.pop(task_id, None)
            else:
                self._tasks[task_id] = previous
            raise

    async def _run_claimed(self, task_id: str, release: Callable[[], None], **run: Any) -> None:
        """A run, then the release of the claim on its session.

        Nothing is awaited after the run says how it ended, so it can be started again as soon as it says so.

        Args:
            task_id: The run, and its session.
            release: Releases the claim.
            **run: Passed to ``_run``.
        """
        try:
            await self._run(task_id, **run)
        finally:
            release()

    def start(
        self, *, input_dir: Path, repos: list[dict], primary_doi_source: str | None, dry_run: bool = False,
        media_dir: Path | None = None, task_id: str | None = None,
    ) -> str:
        """See ``PublishingService.start``."""
        task_id = task_id or self._sessions.new_task_id()
        self._refuse_if_running(task_id)
        release = self._sessions.claim(task_id)
        try:
            primary_doi_source = primary_doi_source or self._default_primary_doi_source(input_dir, repos)
            state = {
                "status": "running", "dry_run": dry_run, "repos": {cfg["repo"]: initial_repo_status() for cfg in repos},
            }
            self._launch(
                task_id, state, release, input_dir=input_dir, repos=repos, primary_doi_source=primary_doi_source,
                dry_run=dry_run, media_dir=media_dir, resume=False,
            )
        except BaseException:
            release()
            raise
        return task_id

    def resume(self, task_id: str, repos: list[dict]) -> str:
        """See ``PublishingService.resume``.

        What was going when the process died is done again, taking what is on disk and at the remote.
        """
        self._refuse_if_running(task_id)
        # Claimed before the session is read: another instance cannot change it in between.
        release = self._sessions.claim(task_id)
        try:
            manifest = self._sessions.read_manifest(task_id)
            if manifest is None or "repos" not in manifest:
                # No session, or one that never got to publishing.
                raise NotPrepared(f"No interrupted publish session found for task {task_id!r}.")
            original = [r["repo"] for r in manifest["repos"]]
            if [cfg["repo"] for cfg in repos] != original:
                raise InvalidRequest(
                    f"This session was for repos {original} — got {[cfg['repo'] for cfg in repos]}. Resume "
                    "with the exact same repos, in the same order, as the original run."
                )
            missing = [key for key in ("repo_status", "dry_run", "created_at", "input_dir") if key not in manifest]
            if missing:
                raise NotPrepared(f"The session of task {task_id!r} cannot be resumed: it lacks {', '.join(missing)}.")
            repo_status = manifest["repo_status"]
            for status in repo_status.values():
                if status["status"] == "running":
                    # It was going when the process died: done again, taking what is on disk and at the remote.
                    status["status"] = "pending"
                    status["error"] = None
            state = {
                "status": "running", "dry_run": manifest["dry_run"], "created_at": manifest["created_at"], "repos": repo_status,
            }
            self._launch(
                task_id, state, release, input_dir=Path(manifest["input_dir"]), repos=repos,
                primary_doi_source=manifest.get("primary_doi_source"), dry_run=manifest["dry_run"],
                media_dir=Path(manifest["media_dir"]) if manifest.get("media_dir") else None, resume=True,
            )
        except BaseException:
            release()
            raise
        return task_id

    # ── the run ──

    def _write_session_manifest(self, task_id: str, job: Job, *, media_dir: Path | None, created_at: str) -> None:
        """Writes what resuming needs.

        It is merged into the manifest there is, which keeps what the earlier phases of the session wrote (the fetch and the
        preprocessing); secrets are never written.

        Args:
            task_id: The run, and its session.
            job: The run.
            media_dir: Where the local images are.
            created_at: When it began.
        """
        existing = self._sessions.read_manifest(task_id) or {}
        self._sessions.write_manifest(task_id, {
            **existing,
            "task_id": task_id,
            "created_at": created_at,
            "phase": "done" if job.task["status"] == "done" else "publishing",
            "status": job.task["status"],
            "error": job.task.get("error"),
            "dry_run": job.dry_run,
            "primary_doi_source": job.primary_doi_source,
            "input_dir": str(job.input_dir),
            "media_dir": str(media_dir) if media_dir else None,
            "repos": [scrub_secrets(cfg, SECRET_CFG_KEYS) for cfg in job.repos],
            "repo_status": job.task["repos"],
            "build_dirs": {repo: str(d) for repo, d in job.build_dirs.items()},
            "input_dirs": {repo: str(d) for repo, d in job.input_dirs.items()},
        })

    def _restore_folders(self, task_id: str, job: Job) -> None:
        """Gives a resumed run the folders it had: the build folders that are still there, and the inputs.

        Args:
            task_id: The run, and its session.
            job: The run.
        """
        manifest = self._sessions.read_manifest(task_id) or {}
        for repo, path in manifest.get("build_dirs", {}).items():
            if self._files.is_directory(Path(path)):
                job.build_dirs[repo] = Path(path)
        # Not checked: an input may be a folder of the user's, trusted as in a run that starts.
        for repo, path in manifest.get("input_dirs", {}).items():
            job.input_dirs[repo] = Path(path)

    def _persist_end(self, job: Job | None) -> None:
        """Writes how a run that did not succeed ended; failing to is logged and does not hide why it ended.

        Args:
            job: The run, or None if it ended before it could be written.
        """
        if job is None:
            return
        try:
            job.persist()
        except Exception:
            logger.warning("Could not write the session of the publication", exc_info=True)

    async def _run(
        self,
        task_id: str, *, input_dir: Path, repos: list[dict], primary_doi_source: str | None,
        dry_run: bool, media_dir: Path | None, settings: RunSettings, resume: bool,
    ) -> None:
        """The three phases of a run, and what is done however it ends.

        Args:
            task_id: The run, and its session.
            input_dir: The product.
            repos: The configurations.
            primary_doi_source: The main DOI.
            dry_run: Whether nothing is published.
            media_dir: Where the local images are.
            settings: The settings.
            resume: Whether it goes on from before.
        """
        task = self._tasks[task_id]
        session_dir: Path | None = None
        job: Job | None = None
        before: dict | None = None
        try:
            # Preparing the session is inside too: a disk that fails here must end the run, not leave it "running".
            session_dir = self._sessions.session_dir(task_id)
            self._files.make_folder(session_dir)
            before = self._sessions.read_manifest(task_id)
            self.session.seed_metadata(session_dir, input_dir)
            # A session made by an earlier fetch or preprocessing began before this.
            created_at = task.get("created_at") or (self._sessions.read_manifest(task_id) or {}).get("created_at") \
                or datetime.now(timezone.utc).isoformat()
            task["created_at"] = created_at
            ready = Job(
                task=task, repos=repos, input_dir=input_dir, session_dir=session_dir,
                primary_doi_source=primary_doi_source, dry_run=dry_run,
            )
            ready.persist = lambda: self._write_session_manifest(task_id, ready, media_dir=media_dir, created_at=created_at)
            if resume:
                self._restore_folders(task_id, ready)
            # Only now may it be written: before its folders are restored, it would overwrite those the session has.
            job = ready

            # Zenodo and B2SHARE link to the Hugging Face dataset of the same run, which is how looking for a previous
            # version finds it from them.
            hfh_repo_in_run = next((c.get("repo_id") for c in repos if c["repo"] == "hfh"), None)
            product_type = self._product_type(input_dir)
            for cfg in repos:
                if cfg["repo"] == "hfh":
                    cfg["product_type"] = product_type  # an AI model goes to a repository of models
                if cfg["repo"] in ("zenodo", "b2share") and hfh_repo_in_run:
                    cfg["related_hfh_repo_id"] = hfh_repo_in_run

            await self._uploading.run(job, settings=settings, media_dir=media_dir)
            await self._crossing.run(job)
            await self.closing.run(job)
            task["status"] = "done"
        except Cancelled:
            task["status"] = "cancelled"
            # What was going waits again; its stage stays, so that resuming goes on from it.
            for status in task["repos"].values():
                if status["status"] == "running":
                    status["status"] = "pending"
            self._persist_end(job)
        except Exception as exc:
            task["status"] = "error"
            task["error"] = str(exc)
            for status in task["repos"].values():
                if status["status"] == "running":
                    status["status"] = "error"
                    status["error"] = str(exc)
            self._persist_end(job)
        finally:
            if task["status"] in ("done", "error", "cancelled"):
                task["finished_at"] = datetime.now(timezone.utc).isoformat()
            if task["status"] in ("done", "error"):
                self.keep_report(task, input_dir=input_dir, dry_run=dry_run)
            # Whatever was released is recorded, also when another repository failed; before the session goes, which
            # says where the product came from.
            if not dry_run:
                self._keep_record(task_id, task, input_dir=input_dir, repos=repos, primary_doi_source=primary_doi_source)
            # Only a run that succeeds removes its session. A dry run publishes nothing, so a session made before it (the
            # working copy of the wizard) is given back as it was, for the real publication that follows.
            if task["status"] == "done" and session_dir is not None:
                if dry_run and before is not None and before.get("phase") != "publishing":
                    self.session.clear_run(session_dir, repos)
                    self._sessions.write_manifest(task_id, before)
                else:
                    self._files.remove_tree(session_dir)
