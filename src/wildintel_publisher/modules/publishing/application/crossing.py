"""The second phase of a run: once every repository has its files, and before any is released, each one cites the DOIs of
the others and is uploaded again if its files changed."""
from __future__ import annotations

import asyncio
from pathlib import Path

from wildintel_publisher.modules.repositories.gbif.domain.ports import GBIFService
from wildintel_publisher.modules.publishing.application.copies import Copies
from wildintel_publisher.modules.publishing.application.doi import DoiCrossing
from wildintel_publisher.modules.publishing.application.job import Job
from wildintel_publisher.modules.publishing.application.repositories import RepositorySteps
from wildintel_publisher.modules.publishing.application.session_files import SessionFiles
from wildintel_publisher.modules.publishing.domain.plan import FINALIZED_STAGES
from wildintel_publisher.modules.publishing.domain.ports import PublicationFiles


class Crossing:
    """Crosses the DOIs of the repositories of a run."""

    def __init__(
        self, *, gbif: GBIFService, files: PublicationFiles, session: SessionFiles, copies: Copies, doi: DoiCrossing,
        steps: dict[str, RepositorySteps],
    ) -> None:
        """Puts the phase together.

        Args:
            gbif: GBIF.
            files: The folders of a run.
            session: The files of the session.
            copies: The copies that are patched.
            doi: Crosses the DOIs.
            steps: What each repository does.
        """
        self._gbif, self._files, self._session = gbif, files, session
        self._copies, self._doi, self._steps = copies, doi, steps

    async def run(self, job: Job) -> None:
        """Crosses the DOIs, unless an earlier run of this session already did.

        It did if any repository got as far as being finalized, and some build folders may be gone by now.

        Args:
            job: The run.
        """
        if any(job.status_of(c["repo"]).get("stage") in {"finalizing"} | FINALIZED_STAGES for c in job.repos):
            return
        if not job.dry_run:
            await self._give_gbif_doi_to_hfh(job)
        await self._cross(job)
        job.persist()

    async def _give_gbif_doi_to_hfh(self, job: Job) -> None:
        """Writes GBIF's DOI in Hugging Face's citation, if both are in the run.

        Done before the rest of the crossing so that GBIF's DOI takes the place of the main DOI there, which only an empty one can be
        given; and before the tag, so that the tag includes it. A failure does not stop the run: the user can do it by hand later.

        Args:
            job: The run.
        """
        gbif_cfg, hfh_cfg = job.config_of("gbif"), job.config_of("hfh")
        gbif_status = job.task["repos"].get("gbif")
        if not (
            gbif_cfg is not None and gbif_status and gbif_status.get("doi") and hfh_cfg is not None
            and gbif_status.get("doi_synced_to_hfh") is not True  # one that failed is tried again on resume
        ):
            return
        try:
            folder = await self._copies.folder(hfh_cfg, session_dir=job.session_dir, build_dir=job.build_dir("hfh"))
            checksums = await self._copies.checksums(hfh_cfg, session_dir=job.session_dir, build_dir=job.build_dir("hfh"))
            await asyncio.to_thread(
                self._gbif.publish_doi_to_hfh,
                gbif_output_dir=Path(gbif_cfg["output_dir"]), hfh_output_dir=folder,
                hfh_repo_id=hfh_cfg["repo_id"], hfh_token=hfh_cfg["token"], checksums_path=checksums,
            )
            # The output folder is filled from the build folder, which has to have the patch too.
            self._session.copy_patches_back(folder, checksums, job.build_dir("hfh"))
            gbif_status["doi_synced_to_hfh"] = True
        except Exception:
            gbif_status["doi_synced_to_hfh"] = False
        job.persist()

    async def _cross(self, job: Job) -> None:
        """Writes in each repository's citation the DOIs of the others and uploads again what changed.

        Only a repository that has a citation and another one's DOI to write in it is patched, and only for it is anything downloaded.

        Args:
            job: The run.
        """
        build_dirs = {repo: d for repo, d in job.build_dirs.items() if self._steps[repo].keeps_files}
        # A repository is patched only if another one has a DOI and it has a citation to write it in; only for those is
        # anything downloaded.
        identifiers = self._doi.collect_identifiers(build_dirs)
        patched = {
            repo for repo, d in build_dirs.items()
            if any(i.repo != repo for i in identifiers) and self._files.is_file(d / "CITATION.cff")
        }
        checksums = {
            cfg["repo"]: await self._copies.checksums(cfg, session_dir=job.session_dir, build_dir=build_dirs[cfg["repo"]])
            for cfg in job.repos if cfg["repo"] in patched
        }
        # Every repository gets its folder, patched or not: the ones with a DOI have to be there with their record.
        folders = {
            cfg["repo"]: await self._copies.folder(
                cfg, session_dir=job.session_dir, build_dir=build_dirs[cfg["repo"]], allow_download=cfg["repo"] in patched,
            )
            for cfg in job.repos if cfg["repo"] in build_dirs
        }
        # Noted before patching: a repository whose second upload fails, or is never reached, is found patched by the next run,
        # which would take it for up to date and release the draft as it was.
        pending = {repo for repo in patched if job.status_of(repo).get("cross_pending")}
        for repo in patched:
            job.status_of(repo)["cross_pending"] = True
        job.persist()
        changed = await asyncio.to_thread(
            self._doi.populate, folders, primary_doi_source=job.primary_doi_source, checksums_paths=checksums,
        )
        for cfg in job.repos:
            repo = cfg["repo"]
            if repo not in patched:
                continue
            if (changed.get(repo) or repo in pending) and job.status_of(repo).get("stage") != "done":
                self._session.copy_patches_back(folders[repo], checksums[repo], job.build_dir(repo))
                if not job.dry_run:  # in a dry run there is nowhere to upload again
                    await self._steps[repo].reupload(cfg, build_dir=job.build_dir(repo))
            job.status_of(repo).pop("cross_pending", None)
            job.persist()
