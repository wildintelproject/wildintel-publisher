"""What a run keeps in its session folder, so that it can go on once the build folders are gone."""
from __future__ import annotations

from pathlib import Path

from wildintel_publisher.modules.repositories.hfh.domain import repository as hfh
from wildintel_publisher.modules.products.domain.envelope import CHECKSUM_FILENAME, METADATA_FILENAME
from wildintel_publisher.modules.products.domain.ports import ProductExport
from wildintel_publisher.modules.publishing.domain.plan import CAPTURED_RECORD_FILENAMES, RECORD_FILENAME_BY_REPO
from wildintel_publisher.modules.publishing.domain.ports import PublicationFiles
from wildintel_publisher.shared.errors import NotPrepared

CITED_FILENAMES = ("CITATION.cff", "README.md")


class SessionFiles:
    """The files of a run's session: the caches of what is patched, the metadata and the records."""

    def __init__(self, files: PublicationFiles, export: ProductExport) -> None:
        """Sets up the files of a session.

        Args:
            files: The folders of a run.
            export: The files of an export.
        """
        self._files, self._export = files, export

    # ── small caches of what the crossing of DOIs patches ──

    def checksums_cache(self, session_dir: Path, repo: str) -> Path:
        """Where a repository's checksums are cached.

        Args:
            session_dir: The folder of the session.
            repo: The repository.

        Returns:
            The file.
        """
        return session_dir / "checksums-cache" / f"{repo}.txt"

    def populate_cache(self, session_dir: Path, repo: str) -> Path:
        """Where a repository's citation and README are cached.

        Args:
            session_dir: The folder of the session.
            repo: The repository.

        Returns:
            The folder.
        """
        return session_dir / "populate-cache" / repo

    def cache_checksums(self, session_dir: Path, repo: str, build_dir: Path) -> None:
        """Keeps a repository's checksums, if the build folder has them.

        Args:
            session_dir: The folder of the session.
            repo: The repository.
            build_dir: Its build folder.
        """
        source = build_dir / CHECKSUM_FILENAME
        if self._files.is_file(source):
            self._files.copy(source, self.checksums_cache(session_dir, repo))

    def cache_citation_and_readme(self, session_dir: Path, repo: str, build_dir: Path) -> None:
        """Keeps a repository's citation and README, those it has.

        Args:
            session_dir: The folder of the session.
            repo: The repository.
            build_dir: Its build folder.
        """
        for filename in CITED_FILENAMES:
            if self._files.is_file(build_dir / filename):
                self._files.copy(build_dir / filename, self.populate_cache(session_dir, repo) / filename)

    def copy_patches_back(self, populate_dir: Path, checksums_path: Path, build_dir: Path) -> None:
        """Takes the patches made on small copies to the build folder, from which the upload and the output read.

        Args:
            populate_dir: The folder patched.
            checksums_path: Its checksums.
            build_dir: Its build folder.
        """
        for filename in CITED_FILENAMES:
            if self._files.is_file(populate_dir / filename):
                self._files.copy(populate_dir / filename, build_dir / filename)
        if self._files.is_file(checksums_path):
            self._files.copy(checksums_path, build_dir / CHECKSUM_FILENAME)

    # ── the session's metadata.json, always there whatever folder is gone ──

    def seed_metadata(self, session_dir: Path, input_dir: Path) -> None:
        """Copies the input's metadata.json to the session, once: an evolved copy is never overwritten, so resuming is safe.

        Args:
            session_dir: The folder of the session.
            input_dir: The product.
        """
        target, source = session_dir / METADATA_FILENAME, input_dir / METADATA_FILENAME
        if not self._files.is_file(target) and self._files.is_file(source):
            self._files.copy(source, target)

    def capture_metadata(self, session_dir: Path, build_dir: Path) -> None:
        """Takes what a repository changed in its metadata.json, such as the homepage in mirror mode.

        ``repos`` is the session's own and is kept.

        Args:
            session_dir: The folder of the session.
            build_dir: Its build folder.
        """
        source, target = build_dir / METADATA_FILENAME, session_dir / METADATA_FILENAME
        if not self._files.is_file(source):
            return
        captured = self._files.read_json(target).get("repos") if self._files.is_file(target) else None
        self._files.copy(source, target)
        if captured:
            meta = self._files.read_json(target)
            meta["repos"] = captured
            self._files.write_json(target, meta)

    def capture_record(self, session_dir: Path, repo: str, build_dir: Path) -> None:
        """Keeps a repository's record under ``repos`` in the session's metadata.json.

        Args:
            session_dir: The folder of the session.
            repo: The repository.
            build_dir: Its build folder.
        """
        filename = CAPTURED_RECORD_FILENAMES.get(repo)
        if not filename:
            return
        record_path, meta_path = build_dir / filename, session_dir / METADATA_FILENAME
        if not self._files.is_file(record_path) or not self._files.is_file(meta_path):
            return
        meta = self._files.read_json(meta_path)
        meta.setdefault("repos", {})[repo] = self._files.read_json(record_path)
        self._files.write_json(meta_path, meta)

    def read_record(self, session_dir: Path, repo: str, build_dir: Path) -> dict:
        """A repository's record: from its build folder, else from the session.

        Args:
            session_dir: The folder of the session.
            repo: The repository.
            build_dir: Its build folder.

        Returns:
            The record.

        Raises:
            NotPrepared: the repository never reserved anything.
        """
        record_path = build_dir / RECORD_FILENAME_BY_REPO[repo]
        if self._files.is_file(record_path):
            return self._files.read_json(record_path)
        meta_path = session_dir / METADATA_FILENAME
        if self._files.is_file(meta_path):
            record = self._files.read_json(meta_path).get("repos", {}).get(repo)
            if record:
                return record
        raise NotPrepared(f"No record found for {repo!r} — neither in {record_path} nor in the session's own metadata.json.")

    def read_hfh_version(self, build_dir: Path, session_dir: Path | None = None) -> str:
        """The version to tag: from ``hfh_record.json``, else the metadata of the build, else what the session kept.

        Args:
            build_dir: Its build folder.
            session_dir: The folder of the session.

        Returns:
            The version; the default one if none says.
        """
        record_path = build_dir / hfh.RECORD_FILENAME
        if self._files.is_file(record_path):
            version = self._files.read_json(record_path).get("version")
            if version:
                return version
        if self._files.is_file(build_dir / METADATA_FILENAME):
            return self._export.metadata(build_dir).get("version") or hfh.DEFAULT_VERSION
        meta_path = session_dir / METADATA_FILENAME if session_dir is not None else None
        if meta_path is None or not self._files.is_file(meta_path):
            return hfh.DEFAULT_VERSION
        # Read as it is: the session's copy has "repos", which the metadata's schema rejects.
        meta = self._files.read_json(meta_path)
        captured = meta.get("repos", {}).get("hfh") or {}
        return captured.get("version") or meta.get("version") or hfh.DEFAULT_VERSION

    def holds_real_record(self, folder: Path) -> bool:
        """Whether a folder has the record of something sent to a repository, which a dry run must not write over.

        Args:
            folder: An output folder.

        Returns:
            True if it has a record that no dry run made.
        """
        return any(
            self._files.is_file(folder / name) and not self._files.read_json(folder / name).get("dry_run")
            for name in RECORD_FILENAME_BY_REPO.values()
        )

    def lock_dir(self, cfg: dict, *, session_dir: Path, build_dir: Path) -> Path:
        """A folder with only the record, which is all releasing needs.

        It is reused if there: releasing rewrites the record, and resuming must go on from that.

        Args:
            cfg: The configuration of the repository.
            session_dir: The folder of the session.
            build_dir: Its build folder.

        Returns:
            The folder.

        Raises:
            NotPrepared: there is no record.
        """
        folder = session_dir / f"{cfg['repo']}-lock"
        filename = RECORD_FILENAME_BY_REPO[cfg["repo"]]
        if self._files.is_file(folder / filename):
            return folder
        record = self.read_record(session_dir, cfg["repo"], build_dir)
        self._files.make_folder(folder)
        self._files.write_json(folder / filename, record)
        return folder

    def clear_run(self, session_dir: Path, repos: list[dict]) -> None:
        """Removes what a run kept in its session besides what the session had before it: the locks and the caches.

        Args:
            session_dir: The folder of the session.
            repos: The repositories of the run.
        """
        for name in ("checksums-cache", "populate-cache", *(f"{cfg['repo']}-lock" for cfg in repos)):
            path = session_dir / name
            if self._files.is_inside(path, session_dir):
                self._files.remove_tree(path)

    def discard_build_artifacts(self, session_dir: Path, repo: str, build_dir: Path | None) -> None:
        """Removes what is big of a finished repository; only ever inside the session, never a caller's folder.

        Args:
            session_dir: The folder of the session.
            repo: The repository.
            build_dir: Its build folder, or None.
        """
        for path in (
            build_dir, session_dir / f"chain-after-{repo}", session_dir / f"{repo}-downloaded",
            session_dir / f"{repo}-download-fallback",
        ):
            if path is not None and self._files.is_inside(path, session_dir):
                self._files.remove_tree(path)
