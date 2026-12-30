"""The small copies of a repository's files that a run patches, got from wherever they still are."""
from __future__ import annotations

import asyncio
from pathlib import Path

from wildintel_publisher.modules.products.domain.envelope import CHECKSUM_FILENAME
from wildintel_publisher.modules.products.domain.ports import ProductExport
from wildintel_publisher.modules.publishing.application.repositories import RepositorySteps
from wildintel_publisher.modules.publishing.application.session_files import CITED_FILENAMES, SessionFiles
from wildintel_publisher.modules.publishing.domain.plan import RECORD_FILENAME_BY_REPO
from wildintel_publisher.modules.publishing.domain.ports import PublicationFiles
from wildintel_publisher.shared.errors import NotPrepared


class Copies:
    """Each file is looked for in the session's cache, then in the build folder and, last, downloaded back from the
    repository itself, which is done once for all the files of a repository."""

    def __init__(
        self, files: PublicationFiles, export: ProductExport, session: SessionFiles, steps: dict[str, RepositorySteps],
    ) -> None:
        """Sets up the copies.

        Args:
            files: The folders of a run.
            export: The files of an export.
            session: The files of the session.
            steps: What each repository does.
        """
        self._files, self._export, self._session, self._steps = files, export, session, steps

    async def chain_input(self, build_dir: Path, chain_dir: Path) -> Path:
        """What the next repository of the chain is given: the product's own files and metadata.json, taken out of the
        build folder of the previous one, which has its extras and may have the product's files only inside a zip.

        Args:
            build_dir: The build folder of the repository that has just uploaded.
            chain_dir: Where to put them; inside the session, so that it survives a crash.

        Returns:
            `chain_dir`.
        """
        meta = await asyncio.to_thread(self._export.metadata, build_dir)
        # Built under another name, so that a folder named chain_dir is always a whole one.
        partial = chain_dir.with_name(f"{chain_dir.name}.partial")
        self._files.remove_tree(partial)
        await asyncio.to_thread(self._export.copy_core, build_dir, partial, meta["product_type"])
        self._files.remove_tree(chain_dir)
        self._files.rename(partial, chain_dir)
        return chain_dir

    async def file(
        self, cfg: dict, *, session_dir: Path, build_dir: Path, filename: str, allow_download: bool = True,
    ) -> Path | None:
        """One file of a repository.

        Args:
            cfg: The repository's configuration.
            session_dir: The folder of the session.
            build_dir: Its build folder, which may be gone.
            filename: The file wanted.
            allow_download: False for a file that is patched only if there is one, such as a README: not having it only
                means this export has none.

        Returns:
            Where it is, or None if it is nowhere.
        """
        cached = self._session.populate_cache(session_dir, cfg["repo"]) / filename
        if self._files.is_file(cached):
            return cached
        in_build_dir = build_dir / filename
        if self._files.is_file(in_build_dir):
            return in_build_dir
        if not allow_download:
            return None
        downloaded_dir = session_dir / f"{cfg['repo']}-download-fallback"
        if not self._files.is_file(downloaded_dir / filename):
            await self.download(cfg, session_dir=session_dir, build_dir=build_dir, target_dir=downloaded_dir)
        found = downloaded_dir / filename
        return found if self._files.is_file(found) else None

    async def download(self, cfg: dict, *, session_dir: Path, build_dir: Path, target_dir: Path) -> None:
        """Gets back from a repository what it has just been given, before it is released.

        Args:
            cfg: The configuration of the repository.
            session_dir: The folder of the session.
            build_dir: Its build folder.
            target_dir: Where to put it.
        """
        await self._steps[cfg["repo"]].download(cfg, session_dir=session_dir, build_dir=build_dir, target_dir=target_dir)

    async def checksums(self, cfg: dict, *, session_dir: Path, build_dir: Path) -> Path:
        """The checksums file to update when a repository's citation is patched.

        Args:
            cfg: The configuration of the repository.
            session_dir: The folder of the session.
            build_dir: Its build folder.

        Returns:
            Where it is.

        Raises:
            NotPrepared: there is none anywhere.
        """
        cached = self._session.checksums_cache(session_dir, cfg["repo"])
        if self._files.is_file(cached):
            return cached
        in_build_dir = build_dir / CHECKSUM_FILENAME
        if self._files.is_file(in_build_dir):
            return in_build_dir
        downloaded = await self.file(cfg, session_dir=session_dir, build_dir=build_dir, filename=CHECKSUM_FILENAME)
        if downloaded is None:
            raise NotPrepared(
                f"No checksums-sha256.txt found for {cfg['repo']!r} — neither cached, in its build_dir, "
                "nor in a fresh download from the real remote."
            )
        return downloaded

    async def folder(self, cfg: dict, *, session_dir: Path, build_dir: Path, allow_download: bool = True) -> Path:
        """A small folder with just what patching a repository's citation needs and what gives its own DOI: CITATION.cff,
        README.md and its record.

        One already made in this run is given back as it is: it may have been patched, and making it again would lose the
        patch.

        Args:
            cfg: The repository's configuration.
            session_dir: The folder of the session.
            build_dir: Its build folder.
            allow_download: Whether CITATION.cff may be downloaded; False for a repository that will not be patched.
                README.md is never downloaded.

        Returns:
            The folder.
        """
        repo = cfg["repo"]
        folder = session_dir / f"{repo}-populate"
        if self._files.is_file(folder / "CITATION.cff"):
            return folder
        self._files.make_folder(folder)
        for filename in CITED_FILENAMES:
            source = await self.file(
                cfg, session_dir=session_dir, build_dir=build_dir, filename=filename,
                allow_download=(allow_download if filename == "CITATION.cff" else False),
            )
            if source is not None:
                self._files.copy(source, folder / filename)
        record_filename = RECORD_FILENAME_BY_REPO.get(repo)
        if record_filename:
            try:
                record = self._session.read_record(session_dir, repo, build_dir)
            except NotPrepared:
                record = None
            if record is not None:
                self._files.write_json(folder / record_filename, record)
        return folder
