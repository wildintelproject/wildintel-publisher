"""The Camtrap DP of a Trapper classification project. No session with Trapper is kept: each call logs in afresh, and no
credential is stored beyond the request that brought it."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Optional, cast

from wildintel_publisher.modules.products.domain.ports import PackageFiles
from wildintel_publisher.modules.sources.application.tasks import BackgroundFetches
from wildintel_publisher.modules.sources.domain.naming import DEFAULT_TIMEOUT, DEFAULT_VERSION, TRAPPER_ZIP_FILENAME, trapper_slug
from wildintel_publisher.modules.sources.domain.ports import SourceFiles, TrapperConfig, TrapperGateway, TrapperService
from wildintel_publisher.shared.errors import MissingCredentials


class TrapperUseCases(TrapperService):
    def __init__(
        self, gateway: TrapperGateway, config: TrapperConfig, files: SourceFiles, package: PackageFiles,
        tasks: BackgroundFetches, say: Callable[[str], None],
    ) -> None:
        self._gateway, self._config, self._files, self._package = gateway, config, files, package
        self._tasks, self._say = tasks, say

    def connection_defaults(self) -> dict:
        url, username, password = self._config.connection()
        return {"base_url": url, "user_name": username, "has_password": bool(password)}

    def resolve_credentials(self, url: str | None, username: str | None, password: str | None) -> tuple[str, str, str]:
        saved_url, saved_username, saved_password = self._config.connection()
        resolved = (url or saved_url, username or saved_username, password or saved_password)
        missing = [name for name, value in zip(("url", "username", "password"), resolved) if not value]
        if missing:
            raise MissingCredentials(f"Missing Trapper {'/'.join(missing)} — provide it, or save it in the configuration first.")
        return cast(tuple[str, str, str], resolved)  # none is missing

    def save_credentials(self, url: str, username: str, password: str) -> None:
        self._config.save_connection(url, username, password)

    def test_connection(self, url: str, username: str, password: str) -> dict:
        return {"ok": True, "research_projects_count": self._gateway.count_research_projects(url, username, password)}

    def check_project(self, *, trapper_url: str, trapper_user: str, trapper_password: str, project_id: int) -> Any:
        return self._gateway.project(trapper_url, trapper_user, trapper_password, project_id)

    def list_research_projects(self, url: str, username: str, password: str) -> list[dict]:
        return self._gateway.research_projects(url, username, password)

    def list_classification_projects(self, url: str, username: str, password: str, research_project_pk: int) -> list[dict]:
        return self._gateway.classification_projects(url, username, password, research_project_pk)

    def list_deployments(self, url: str, username: str, password: str, classification_project_pk: int) -> list[dict]:
        return self._gateway.deployments(url, username, password, classification_project_pk)

    def fetch_package(
        self, *, trapper_url: str, trapper_user: str, trapper_password: str, project_id: int, deployment_id: str,
        output_dir: Path, clear_cache: bool = False, timeout: int = DEFAULT_TIMEOUT, title: Optional[str] = None,
        description: Optional[str] = None, version: Optional[str] = None, license_id: Optional[str] = None,
        license_name: Optional[str] = None, license_url: Optional[str] = None, include_events: bool = True,
        retry_attempts: int = 3, retry_wait_seconds: float = 2.0,
    ) -> Path:
        """Args:
            deployment_id: limits the package to it. The server filters by partial match on the `deployment_id` text (e.g.
                "r0007-dona_0018"), not by a numeric key whatever trapper-client says: one string, not a list.
            timeout: network timeout to generate and download; generating takes long with clear_cache or large projects.
            title, description, version: written by Trapper in datapackage.json. Its 'licenses'/'keywords' parameters are
                deliberately not used: how it parses lists is not verified.
            license_id, license_name, license_url: patched into the license scopes Trapper left as "private".
            include_events: event-level observations too. The API's default is False, so it is always sent.
            retry_attempts, retry_wait_seconds: retries of each call that times out or cannot connect.

        Returns output_dir/<project-deployment-events>, with the extracted package and its zip. A folder already there is
        returned without touching the network, unless `clear_cache`.

        Raises:
            RuntimeError: Trapper could not generate the package, a timeout, or the server is unreachable.
        """
        destination = output_dir / trapper_slug(project_id, deployment_id, include_events)
        if clear_cache:
            self._files.remove(destination)
        if self._files.has_content(destination):
            self._say(f"[green]✔  Reusing the already-fetched Camtrap DP at {destination}[/green]")
            return destination

        options: dict = {"include_events": include_events}
        for name, value in (("title", title), ("description", description), ("version", version)):
            if value:
                options[name] = value
        content = self._gateway.package(
            trapper_url, trapper_user, trapper_password, project_id=project_id, deployment_id=deployment_id,
            clear_cache=clear_cache, timeout=timeout, options=options, retry_attempts=retry_attempts,
            retry_wait_seconds=retry_wait_seconds, say=self._say,
        )

        self._say(f"Extracting to {destination} ...")
        self._files.extract(content, destination, TRAPPER_ZIP_FILENAME)
        self._package.decompress(destination)
        if license_id:
            # WildINTEL policy: every dataset is published under CC-BY-NC-4.0, the default of the settings; fixed on
            # purpose, not meant to vary by project.
            self._package.fix_license(destination, license_id=license_id, license_name=license_name, license_url=license_url)
        self._say(f"[green]✔  Camtrap DP for project {project_id} ready in {destination}[/green]")
        return destination

    def _download(self, task_id: str, username: str, password: str, params: dict, output_dir: Path, *, record_start: bool) -> None:
        defaults = self._config.fetch_defaults()

        def work() -> Path:
            return self.fetch_package(
                trapper_url=params["url"], trapper_user=username, trapper_password=password,
                project_id=params["project_id"], deployment_id=params["deployment_id"], output_dir=output_dir,
                clear_cache=params["clear_cache"], title=defaults.title, description=defaults.description,
                version=DEFAULT_VERSION, license_id=defaults.license.id, license_name=defaults.license.name,
                license_url=defaults.license.url, include_events=params["include_events"],
                retry_attempts=defaults.retry_attempts, retry_wait_seconds=defaults.retry_wait_seconds,
            )

        self._tasks.launch(task_id, params, output_dir, work, record_start=record_start)

    def start_download(
        self, *, url: str, username: str, password: str, project_id: int, deployment_id: str, clear_cache: bool = False,
        include_events: bool = True,
    ) -> str:
        task_id, output_dir = self._tasks.new_task()
        params = {
            "url": url, "project_id": project_id, "deployment_id": deployment_id,
            "clear_cache": clear_cache, "include_events": include_events,
        }
        self._download(task_id, username, password, params, output_dir, record_start=True)
        return task_id

    def resume_download(self, task_id: str, *, username: str, password: str) -> str:
        """The same project, deployment and url as before, with credentials given again. Completed work is not redone
        because `fetch_package` skips what is already there."""
        fetch = self._tasks.manifest_of(task_id, "Trapper fetch")
        self._download(task_id, username, password, fetch["params"], Path(fetch["output_dir"]), record_start=False)
        return task_id

    def download_status(self, task_id: str) -> dict[str, Any] | None:
        return self._tasks.status(task_id)
