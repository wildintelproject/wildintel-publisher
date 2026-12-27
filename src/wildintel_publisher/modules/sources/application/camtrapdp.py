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
    """A Camtrap DP from a URL or a folder. Neither changes the original. See ``CamtrapSourceService``."""
    def __init__(
        self, files: SourceFiles, package: PackageFiles, license_setting: LicenseSetting, sessions: SessionsService,
        archives: BackgroundFetches, locals_: BackgroundFetches,
    ) -> None:
        """Puts the use cases together.

        Args:
            files: The files of the sources.
            package: The files of a package.
            license_setting: Gives the licence of the settings.
            sessions: The sessions.
            archives: The fetches of zips.
            locals_: The records of the folders.
        """
        self._files, self._package, self._license = files, package, license_setting
        self._sessions, self._archives, self._locals = sessions, archives, locals_

    def _fix_license(self, package_dir: Path) -> None:
        """Replaces a licence left as private with the one of the settings, as a fetch from Trapper does.

        A package from a folder or a URL is often an export of Trapper got by hand.

        Args:
            package_dir: The folder of the package.
        """
        license_ = self._license()  # of the active settings, which can change while the app runs
        if license_.id:
            self._package.fix_license(package_dir, license_id=license_.id, license_name=license_.name, license_url=license_.url)

    def fetch_archive(self, url: str, output_dir: Path, *, clear_cache: bool = False, timeout: int = DEFAULT_TIMEOUT) -> Path:
        """See ``CamtrapSourceService.fetch_archive``."""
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
        """See ``CamtrapSourceService.copy_local_source``."""
        if not self._files.is_directory(source_dir):
            raise InvalidRequest(f"{source_dir} does not exist or is not a directory.")
        destination = output_dir / self._files.identity(source_dir) if use_hash_subdir else output_dir
        self._files.remove(destination)
        self._package.copy_core(source_dir, destination)
        self._package.decompress(destination)
        self._fix_license(destination)
        self._package.validate(destination)
        return destination

    def copy_local_zip(self, archive: Path, output_dir: Path) -> Path:
        """Takes the package of a zip on this computer, as the one at an address is.

        Args:
            archive: The zip.
            output_dir: Where the working copy goes; what an earlier attempt left there is replaced.

        Returns:
            ``output_dir``.

        Raises:
            InvalidProduct: it is not a zip, or it holds no Camtrap DP.
        """
        with self._files.extracted(archive) as extracted:
            root = self._package.root(extracted)
            self._package.decompress(root)
            self._fix_license(root)
            self._package.validate(root)
            self._files.move(root, output_dir)
        return output_dir

    def _fetch(self, task_id: str, params: dict, output_dir: Path, *, record_start: bool) -> None:
        """Launches a fetch.

        Args:
            task_id: The session.
            params: What it was asked for.
            output_dir: Its folder.
            record_start: Write it in the session now.
        """
        self._archives.launch(
            task_id, params, output_dir,
            lambda: self.fetch_archive(params["url"], output_dir, clear_cache=params["clear_cache"]),
            record_start=record_start,
        )

    def start_fetch(self, url: str, *, clear_cache: bool = False) -> str:
        """See ``CamtrapSourceService.start_fetch``."""
        task_id, output_dir = self._archives.new_task()
        self._fetch(task_id, {"url": url, "clear_cache": clear_cache}, output_dir, record_start=True)
        return task_id

    def resume_fetch(self, task_id: str) -> str:
        """See ``CamtrapSourceService.resume_fetch``."""
        fetch = self._archives.manifest_of(task_id, "archive fetch")
        self._fetch(task_id, fetch["params"], Path(fetch["output_dir"]), record_start=False)
        return task_id

    def fetch_status(self, task_id: str) -> dict[str, Any] | None:
        """See ``CamtrapSourceService.fetch_status``."""
        return self._archives.status(task_id)

    def resolve_local_source(self, path: str, *, task_id: str | None = None) -> dict[str, Any]:
        """See ``CamtrapSourceService.resolve_local_source``."""
        task_id = task_id or self._sessions.new_task_id()
        output_dir = self._sessions.session_dir(task_id) / "source"
        fetch = self._locals.fetch_record({"path": path}, output_dir)
        try:
            # What was typed may have spaces around it, or start with ~.
            source = Path(path.strip()).expanduser()
            # A zip on this computer is taken as the one at an address is, and anything else is a folder.
            if source.suffix.lower() == ".zip" and not self._files.is_directory(source):
                working_dir = self.copy_local_zip(source, output_dir)
            else:
                working_dir = self.copy_local_source(source, output_dir, use_hash_subdir=False)
            fetch["input_dir"] = str(working_dir)
            self._locals.record(task_id, fetch, "done")
            return {"status": "valid", "workingDir": str(working_dir), "sourceDir": str(source), "taskId": task_id, "error": None}
        except Exception as exc:
            self._locals.record(task_id, fetch, "error", str(exc))
            return {"status": "invalid", "workingDir": None, "sourceDir": path, "taskId": task_id, "error": str(exc)}
