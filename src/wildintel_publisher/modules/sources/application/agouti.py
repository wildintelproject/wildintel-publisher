"""A Camtrap DP from an Agouti project: ask for its export, wait for it, download it."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Callable

from wildintel_publisher.modules.products.domain.ports import PackageFiles
from wildintel_publisher.modules.sources.application.tasks import BackgroundFetches
from wildintel_publisher.modules.sources.domain.naming import agouti_slug
from wildintel_publisher.modules.sources.domain.ports import (
    AgoutiConfig,
    AgoutiConnection,
    AgoutiExport,
    AgoutiGateway,
    AgoutiService,
    SourceFiles,
)
from wildintel_publisher.shared.errors import MissingCredentials, SourceError

POLL_SECONDS = 10.0


class AgoutiUseCases(AgoutiService):
    """Agouti as a source. See ``AgoutiService``."""
    def __init__(
        self, gateway: AgoutiGateway, config: AgoutiConfig, files: SourceFiles, package: PackageFiles,
        tasks: BackgroundFetches, say: Callable[[str], None], *, wait: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Puts the use cases together.

        Args:
            gateway: The API of Agouti.
            config: The settings of Agouti.
            files: The files of the sources.
            package: The files of a package.
            tasks: The fetches in the background.
            say: Tells the person how it goes.
            wait: Waits some seconds.
            clock: Gives the time, in seconds.
        """
        self._gateway, self._config, self._files, self._package = gateway, config, files, package
        self._tasks, self._say, self._wait, self._clock = tasks, say, wait, clock

    def connection_defaults(self) -> dict:
        """See ``AgoutiService.connection_defaults``."""
        saved = self._config.connection()
        return {"base_url": saved.base_url, "has_api_key": bool(saved.api_key or self._config.environment_key())}

    def resolve_connection(self, base_url: str | None, api_key: str | None) -> AgoutiConnection:
        """See ``AgoutiService.resolve_connection``."""
        saved = self._config.connection()
        url = (base_url or saved.base_url).rstrip("/")
        # A saved key sent to another address would give it away.
        if not api_key and url == saved.base_url.rstrip("/"):
            api_key = saved.api_key or self._config.environment_key()
        if not api_key:
            raise MissingCredentials("Missing Agouti API key — provide it, or save it in the configuration first.")
        return AgoutiConnection(url, api_key)

    def save_connection(self, connection: AgoutiConnection) -> None:
        """See ``AgoutiService.save_connection``."""
        self._config.save_connection(connection)

    def list_projects(self, connection: AgoutiConnection) -> list[dict]:
        """See ``AgoutiService.list_projects``."""
        return self._gateway.projects(connection)

    def _export_to_wait_for(self, connection: AgoutiConnection, project_id: str) -> AgoutiExport:
        """The export being prepared, or a new one.

        Args:
            connection: Where and with which key.
            project_id: The project.

        Returns:
            The export.
        """
        for export in self._gateway.exports(connection, project_id):
            if not export.completed and not export.error:
                self._say("Agouti is already preparing an export of this project — waiting for it.")
                return export
        self._say("Asking Agouti for a Camtrap DP export of the project...")
        return self._gateway.create_export(connection, project_id)

    def _download_when_ready(self, connection: AgoutiConnection, project_id: str, target: Path) -> None:
        """Waits for an export and downloads it.

        Args:
            connection: Where and with which key.
            project_id: The project.
            target: The zip to write.

        Raises:
            SourceError: Agouti could not make it, or it is not ready in the time of the settings.
        """
        export = self._export_to_wait_for(connection, project_id)
        deadline = self._clock() + self._config.export_timeout_seconds()
        while True:
            if export.error:
                raise SourceError(f"Agouti could not make the export: {export.error}")
            if export.completed and self._gateway.download(connection, project_id, export.id, target):
                return
            if self._clock() >= deadline:
                raise SourceError(
                    "Agouti is still preparing the export. Try again later: the same export will be waited for."
                )
            self._wait(POLL_SECONDS)
            export = self._gateway.export(connection, project_id, export.id)

    def fetch_package(
        self, connection: AgoutiConnection, project_id: str, output_dir: Path, *, clear_cache: bool = False,
    ) -> Path:
        """See ``AgoutiService.fetch_package``."""
        destination = output_dir / agouti_slug(project_id)
        if clear_cache:
            self._files.remove(destination)
        if self._files.has_content(destination):
            self._say(f"[green]✔  Reusing the already-fetched Camtrap DP at {destination}[/green]")
            return destination

        with self._files.scratch() as scratch:
            archive = scratch / "agouti.zip"
            self._download_when_ready(connection, project_id, archive)
            # Moved into place only once whole and valid, so that a failed attempt is not taken for a fetched package.
            with self._files.extracted(archive) as extracted:
                root = self._package.root(extracted)
                self._package.decompress(root)
                self._package.validate(root)
                self._files.move(root, destination)
        self._say(f"[green]✔  Camtrap DP of the Agouti project ready in {destination}[/green]")
        return destination

    def _download(self, task_id: str, connection: AgoutiConnection, params: dict, output_dir: Path, *, record_start: bool) -> None:
        """Launches a fetch.

        Args:
            task_id: The session.
            connection: Where and with which key.
            params: What it was asked for.
            output_dir: Its folder.
            record_start: Write it in the session now.
        """
        self._tasks.launch(
            task_id, params, output_dir,
            lambda: self.fetch_package(connection, params["project_id"], output_dir, clear_cache=params["clear_cache"]),
            record_start=record_start,
        )

    def start_download(self, connection: AgoutiConnection, project_id: str, *, clear_cache: bool = False) -> str:
        """See ``AgoutiService.start_download``."""
        task_id, output_dir = self._tasks.new_task()
        # Never the key: this is kept in the session.
        params = {"url": connection.base_url, "project_id": project_id, "clear_cache": clear_cache}
        self._download(task_id, connection, params, output_dir, record_start=True)
        return task_id

    def resume_download(self, task_id: str, connection: AgoutiConnection) -> str:
        """See ``AgoutiService.resume_download``."""
        fetch = self._tasks.manifest_of(task_id, "Agouti fetch")
        self._download(task_id, connection, fetch["params"], Path(fetch["output_dir"]), record_start=False)
        return task_id

    def download_status(self, task_id: str) -> dict[str, Any] | None:
        """See ``AgoutiService.download_status``."""
        return self._tasks.status(task_id)
