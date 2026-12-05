"""A Camtrap DP from a public URL of a zip, or from a folder: two of its three sources, with Trapper. Neither ever
changes the original, since preparing a product works in place."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.domain.ports import PackageFiles
from wildintel_publisher.modules.sessions.domain.ports import SessionsService
from wildintel_publisher.modules.sources.application.tasks import BackgroundFetches
from wildintel_publisher.modules.sources.domain.naming import DEFAULT_TIMEOUT, archive_slug, is_url
from wildintel_publisher.modules.sources.domain.ports import CamtrapSourceService, LicenseSetting, SourceFiles
from wildintel_publisher.shared.errors import InvalidRequest


class CamtrapSourceUseCases(CamtrapSourceService):
    def __init__(
        self, files: SourceFiles, package: PackageFiles, license_setting: LicenseSetting, sessions: SessionsService,
        archives: BackgroundFetches, locals_: BackgroundFetches,
    ) -> None:
        self._files, self._package, self._license = files, package, license_setting
        self._sessions, self._archives, self._locals = sessions, archives, locals_

    def _fix_license(self, package_dir: Path) -> None:
        """A package from a folder or a URL is often a Trapper export got by hand, with its "private" placeholder: it gets
        the license of the settings, as a fetch from Trapper does."""
        license_ = self._license()  # of the active settings, which can change while the app runs
        if license_.id:
            self._package.fix_license(package_dir, license_id=license_.id, license_name=license_.name, license_url=license_.url)

    def fetch_archive(self, url: str, output_dir: Path, *, clear_cache: bool = False, timeout: int = DEFAULT_TIMEOUT) -> Path:
        """Kept extracted in output_dir/<name>, so the URL can then serve as GBIF's archive URL. What is already there is
        reused unless `clear_cache`.

        Raises:
            RuntimeError: not http(s), not downloadable, not a zip, or not a valid Camtrap DP.
        """
        if not is_url(url):
            raise InvalidRequest(f"Source URL must be a public http(s) URL, got: {url}")
        destination = output_dir / archive_slug(url)
        if clear_cache:
            self._files.remove(destination)
        if self._files.has_content(destination):
            return destination

        with self._files.downloaded_archive(url, timeout) as extracted:
            root = self._package.root(extracted)
            # An archive made elsewhere may carry gzipped tables.
            self._package.decompress(root)
            self._fix_license(root)
            self._package.validate(root)
            self._files.move(root, destination)
        return destination

    def copy_local_source(self, source_dir: Path, output_dir: Path, *, use_hash_subdir: bool = True) -> Path:
        """Only datapackage.json and the tables are copied: media with relative paths stay in `source_dir`, read from there
        by the mirror step. Copied anew each time (they are small, and a cache could be stale).

        `use_hash_subdir` puts each source in its own subfolder, for an output_dir shared by several (the CLI); a session's
        own folder does not need it.

        Raises:
            RuntimeError: `source_dir` is not a folder, or the copy does not pass validation.
        """
        if not self._files.is_directory(source_dir):
            raise InvalidRequest(f"{source_dir} does not exist or is not a directory.")
        destination = output_dir / self._files.identity(source_dir) if use_hash_subdir else output_dir
        self._files.remove(destination)
        self._package.copy_core(source_dir, destination)
        self._package.decompress(destination)
        self._fix_license(destination)
        self._package.validate(destination)
        return destination

    def _fetch(self, task_id: str, params: dict, output_dir: Path, *, record_start: bool) -> None:
        self._archives.launch(
            task_id, params, output_dir,
            lambda: self.fetch_archive(params["url"], output_dir, clear_cache=params["clear_cache"]),
            record_start=record_start,
        )

    def start_fetch(self, url: str, *, clear_cache: bool = False) -> str:
        task_id, output_dir = self._archives.new_task()
        self._fetch(task_id, {"url": url, "clear_cache": clear_cache}, output_dir, record_start=True)
        return task_id

    def resume_fetch(self, task_id: str) -> str:
        fetch = self._archives.manifest_of(task_id, "archive fetch")
        self._fetch(task_id, fetch["params"], Path(fetch["output_dir"]), record_start=False)
        return task_id

    def fetch_status(self, task_id: str) -> dict[str, Any] | None:
        return self._archives.status(task_id)

    def resolve_local_source(self, path: str, *, task_id: str | None = None) -> dict[str, Any]:
        """Synchronous: a few small files. The first call of a form makes a session; later ones (the live preview, as the
        path is edited) give its id back, so that one session is reused. "taskId" is set even on failure."""
        task_id = task_id or self._sessions.new_task_id()
        output_dir = self._sessions.session_dir(task_id) / "source"
        fetch = self._locals.fetch_record({"path": path}, output_dir)
        try:
            working_dir = self.copy_local_source(Path(path), output_dir, use_hash_subdir=False)
            fetch["input_dir"] = str(working_dir)
            self._locals.record(task_id, fetch, "done")
            return {"status": "valid", "workingDir": str(working_dir), "sourceDir": path, "taskId": task_id, "error": None}
        except Exception as exc:
            self._locals.record(task_id, fetch, "error", str(exc))
            return {"status": "invalid", "workingDir": None, "sourceDir": path, "taskId": task_id, "error": str(exc)}
