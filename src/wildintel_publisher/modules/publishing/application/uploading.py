"""The first phase of a run: every repository prepares and uploads its files, one after another, each one given what the
one before hands on. Those that give a DOI reserve it here."""
from __future__ import annotations

import asyncio
from pathlib import Path

from wildintel_publisher.modules.products.domain.envelope import METADATA_FILENAME
from wildintel_publisher.modules.products.domain.ports import ProductExport
from wildintel_publisher.modules.publishing.application.copies import Copies
from wildintel_publisher.modules.publishing.application.job import Job
from wildintel_publisher.modules.publishing.application.repositories import RepositorySteps, Upload
from wildintel_publisher.modules.publishing.application.session_files import SessionFiles
from wildintel_publisher.modules.publishing.domain.plan import UPLOADED_STAGES, require_repo_allowed
from wildintel_publisher.modules.publishing.domain.ports import PublicationFiles
from wildintel_publisher.shared.errors import NotPrepared
from wildintel_publisher.modules.publishing.domain.ports import RunSettings


class Uploading:
    """Uploads to the repositories of a run."""

    def __init__(
        self, *, files: PublicationFiles, export: ProductExport, session: SessionFiles, copies: Copies,
        steps: dict[str, RepositorySteps],
    ) -> None:
        """Puts the phase together.

        Args:
            files: The folders of a run.
            export: The files of an export.
            session: The files of the session.
            copies: Makes what the next repository is given.
            steps: What each repository does.
        """
        self._files, self._export, self._session = files, export, session
        self._copies, self._steps = copies, steps

    async def run(self, job: Job, *, settings: RunSettings, media_dir: Path | None) -> None:
        """Uploads to each repository that has not got its files yet.

        Args:
            job: The run.
            settings: The settings of the app.
            media_dir: Where the local images really are; the product's own folder if not told.

        Raises:
            NotAccepted: a repository does not take this type of product.
            Cancelled: the user pressed Stop.
            Exception: whatever a repository fails with.
        """
        current_input = job.input_dir
        for position, cfg in enumerate(job.repos):
            repo = cfg["repo"]
            steps = self._steps[repo]
            status = job.status_of(repo)
            # The next one is handed something only if there is one and this one has files to take it from.
            chain_dir = job.session_dir / f"chain-after-{repo}"
            hands_on = position < len(job.repos) - 1 and steps.keeps_files
            job.check_not_cancelled()

            if status.get("stage") in UPLOADED_STAGES:
                if hands_on and cfg.get("output_mode", "prepared") != "passthrough":
                    if self._files.is_directory(chain_dir):
                        current_input = chain_dir
                    elif any(job.status_of(c["repo"]).get("stage") not in UPLOADED_STAGES for c in job.repos[position + 1:]):
                        # The run was cut while building it, and a later repository still needs it.
                        build_dir = job.build_dirs.get(repo) or job.session_dir / f"{repo}-build"
                        current_input = await self._copies.chain_input(build_dir, chain_dir)
                continue

            status["status"] = "running"
            job.input_dirs[repo] = current_input
            build_dir = job.build_dirs.get(repo) or job.session_dir / f"{repo}-build"
            self._files.make_folder(build_dir)
            job.build_dirs[repo] = build_dir
            job.persist()

            await self._require_allowed(current_input, repo)
            await steps.upload(cfg, Upload(
                input_dir=current_input, build_dir=build_dir, metadata=settings.of(repo), status=status, dry_run=job.dry_run,
                # What one is handed has the metadata but not the local images: each is told where the original ones are.
                media_dir=media_dir or job.input_dir, media_cache_dir=job.session_dir / "media-cache",
            ))
            status["stage"] = "uploaded"
            self._keep_in_session(job, repo, build_dir)
            if not steps.keeps_files and self._files.is_file(current_input / METADATA_FILENAME):
                # Its input is deleted after the crossing, and moving GBIF to the tag still needs this metadata.json.
                self._files.copy(current_input / METADATA_FILENAME, job.session_dir / f"{repo}-input" / METADATA_FILENAME)
            job.persist()
            # With "passthrough" the next one gets what this one got.
            if hands_on and cfg.get("output_mode", "prepared") != "passthrough":
                current_input = await self._copies.chain_input(build_dir, chain_dir)

    async def _require_allowed(self, input_dir: Path, repo: str) -> None:
        """Stops a product the repository does not take.

        Args:
            input_dir: What it would be given.
            repo: The repository.

        Raises:
            NotAccepted: it does not take this type.
            InvalidProduct: metadata.json is there and cannot be read.
        """
        try:
            meta = await asyncio.to_thread(self._export.metadata, input_dir)
        except NotPrepared:
            return  # without metadata.json there is no type to check
        require_repo_allowed(meta["product_type"], repo)

    def _keep_in_session(self, job: Job, repo: str, build_dir: Path) -> None:
        """Keeps in the session what the later phases need of a build folder.

        Args:
            job: The run.
            repo: The repository.
            build_dir: Its build folder.
        """
        self._session.capture_metadata(job.session_dir, build_dir)
        self._session.capture_record(job.session_dir, repo, build_dir)
        self._session.cache_checksums(job.session_dir, repo, build_dir)
        self._session.cache_citation_and_readme(job.session_dir, repo, build_dir)
