"""The last phase of a run: the output folders are filled, what was uploaded is released and, once Hugging Face has its
tag, GBIF is moved to it."""
from __future__ import annotations

import asyncio
from pathlib import Path

from wildintel_publisher.modules.publishing.application.job import Job
from wildintel_publisher.modules.publishing.application.repositories import GbifSteps, RepositorySteps
from wildintel_publisher.modules.publishing.application.session_files import SessionFiles
from wildintel_publisher.modules.publishing.domain.plan import FINALIZED_STAGES, archive_url_for_tag
from wildintel_publisher.modules.publishing.domain.ports import PublicationFiles


class Closing:
    """Finishes a run."""

    def __init__(self, *, files: PublicationFiles, session: SessionFiles, steps: dict[str, RepositorySteps],
                 gbif: GbifSteps) -> None:
        """Puts the phase together.

        Args:
            files: The folders of a run.
            session: The files of the session.
            steps: What each repository does.
            gbif: The steps of GBIF.
        """
        self._files, self._session, self._steps, self._gbif = files, session, steps, gbif

    async def run(self, job: Job) -> None:
        """Finalizes every repository, then releases them in order, and moves GBIF to the tag.

        Args:
            job: The run.

        Raises:
            Cancelled: the user pressed Stop.
        """
        await self._finalize_all(job)
        await self._release_all(job)
        if not job.dry_run:
            await self._move_gbif_to_the_tag(job)

    async def finalize(
        self, cfg: dict, *, session_dir: Path, build_dir: Path, previous_output_dir: str, dry_run: bool,
    ) -> str | None:
        """Fills the output folder of a repository.

        It is done before releasing because the files cannot change any more, which lets the build folder go.

        Args:
            cfg: The repository's configuration.
            session_dir: The folder of the session.
            build_dir: Its build folder.
            previous_output_dir: What the repository before it hands on.
            dry_run: Whether nothing is published.

        Returns:
            What this repository hands on: its folder, or the previous one if its output mode is "passthrough"; None if
            it has no output folder.
        """
        if not cfg.get("output_dir"):
            return None
        output_dir = Path(cfg["output_dir"])
        steps = self._steps[cfg["repo"]]
        if not steps.keeps_files:
            return str(output_dir)  # what it has to leave there it left on registering
        if dry_run and self._session.holds_real_record(output_dir):
            return None  # what is there is of a real publication: a dry run leaves it as it is
        await steps.copy_output(build_dir=build_dir, output_dir=output_dir)
        if cfg.get("output_mode", "prepared") == "passthrough":
            return previous_output_dir
        return str(output_dir)

    async def _finalize_all(self, job: Job) -> None:
        """Fills every output folder and lets the build folders go.

        Args:
            job: The run.

        Raises:
            Cancelled: the user pressed Stop.
        """
        job.check_not_cancelled()
        previous_output_dir = str(job.input_dir)
        for cfg in job.repos:
            repo = cfg["repo"]
            status = job.status_of(repo)
            if status.get("stage") in FINALIZED_STAGES:  # done before an interruption
                if status.get("output_dir"):
                    previous_output_dir = status["output_dir"]
                continue
            status["stage"] = "finalizing"
            output_dir = await self.finalize(
                cfg, session_dir=job.session_dir, build_dir=job.build_dir(repo),
                previous_output_dir=previous_output_dir, dry_run=job.dry_run,
            )
            status["output_dir"] = output_dir
            status["stage"] = "finalized"
            previous_output_dir = output_dir or previous_output_dir
            self._session.discard_build_artifacts(job.session_dir, repo, job.build_dirs.pop(repo, None))
            job.persist()
        # Nothing is uploaded from here on.
        self._files.remove_tree(job.session_dir / "media-cache")

    async def _release_all(self, job: Job) -> None:
        """Releases each repository that is not released yet; never twice.

        Args:
            job: The run.

        Raises:
            Cancelled: the user pressed Stop.
        """
        for cfg in job.repos:
            repo = cfg["repo"]
            status = job.status_of(repo)
            if status.get("stage") == "done":  # never released twice
                continue
            job.check_not_cancelled()
            status["stage"] = "releasing"
            await self._steps[repo].release(
                cfg, session_dir=job.session_dir, build_dir=job.build_dirs.get(repo) or job.session_dir / f"{repo}-build",
                status=status, dry_run=job.dry_run, save=job.persist,
            )
            status["status"] = "done"
            status["stage"] = "done"
            job.persist()

    async def _move_gbif_to_the_tag(self, job: Job) -> None:
        """Points GBIF at the tag Hugging Face has just got instead of its ``main`` branch.

        A later version would change ``main``. A failure does not stop the run: the dataset still works against it.

        Args:
            job: The run.
        """
        gbif_cfg, hfh_cfg = job.config_of("gbif"), job.config_of("hfh")
        status = job.task["repos"].get("gbif")
        if gbif_cfg is None or status is None or hfh_cfg is None or status.get("archive_repointed_to_tag") is not None:
            return
        try:
            version = await asyncio.to_thread(
                self._session.read_hfh_version, job.build_dirs.get("hfh") or job.session_dir / "hfh-build", job.session_dir,
            )
            url = archive_url_for_tag(gbif_cfg["archive_url"], version)
            kept_input = job.session_dir / "gbif-input"
            if url is None:  # an archive given by hand, not one of Hugging Face
                status["archive_repointed_to_tag"] = False
            else:
                await self._gbif.register(
                    {**gbif_cfg, "archive_url": url},
                    input_dir=kept_input if self._files.is_directory(kept_input) else job.input_dirs["gbif"],
                    status=status, dry_run=False,
                )
                status["archive_repointed_to_tag"] = True
        except Exception:
            status["archive_repointed_to_tag"] = False
        job.persist()
