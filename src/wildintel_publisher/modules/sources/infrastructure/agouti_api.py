"""AgoutiGateway over Agouti's REST API (https://api.agouti.eu/docs/)."""
from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

from wildintel_publisher.modules.sources.domain.ports import AgoutiConnection, AgoutiExport, AgoutiGateway
from wildintel_publisher.shared.errors import BadCredentials, SourceError

TIMEOUT = 60.0


class _Project(BaseModel):
    """A project, as Agouti answers it."""
    model_config = ConfigDict(extra="ignore")
    id: str
    name: str | None = None


class _Export(BaseModel):
    """Of ``ProjectExportResponse``. Its ``status`` has no documented values, so what is read is when it ended."""
    model_config = ConfigDict(extra="ignore")
    id: str
    completedAt: str | None = None
    error: str | None = None

    def as_export(self) -> AgoutiExport:
        """The export, as the module has it.

        Returns:
            Completed once it has a date of completion.
        """
        return AgoutiExport(self.id, completed=bool(self.completedAt), error=self.error or None)


class HttpAgoutiGateway(AgoutiGateway):
    """``AgoutiGateway`` over HTTP."""
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        """Sets up the gateway.

        Args:
            transport: Another transport, for the tests.
        """
        self._transport = transport

    def _client(self) -> httpx.Client:
        """A client for one call.

        Returns:
            It.
        """
        return httpx.Client(timeout=TIMEOUT, transport=self._transport)

    @staticmethod
    def _check(response: httpx.Response) -> None:
        """Refuses a failed answer.

        Args:
            response: The answer.

        Raises:
            BadCredentials: 401 or 403.
            SourceError: 404 or any other error.
        """
        if response.status_code in (401, 403):
            raise BadCredentials(f"Agouti refused the API key (HTTP {response.status_code}).")
        if response.status_code == 404:
            raise SourceError("Agouti has no such project or export.")
        if response.status_code >= 400:
            raise SourceError(f"Agouti answered HTTP {response.status_code}.")

    def _json(self, connection: AgoutiConnection, method: str, path: str, **kwargs: Any) -> Any:
        """Calls the API and reads its JSON.

        Args:
            connection: Where and with which key.
            method: The HTTP method.
            path: The path after ``/v1``.
            **kwargs: Passed to the request.

        Returns:
            What it answered.

        Raises:
            BadCredentials: the key was refused.
            SourceError: no answer, an error, or not JSON.
        """
        try:
            with self._client() as client:
                response = client.request(
                    method, f"{connection.base_url}/v1{path}", headers={"X-API-KEY": connection.api_key or ""}, **kwargs,
                )
            self._check(response)
            return response.json()
        except httpx.HTTPError as exc:
            raise SourceError(f"Could not connect to Agouti at {connection.base_url}: {exc}") from exc
        except ValueError as exc:
            if isinstance(exc, (SourceError, BadCredentials)):
                raise
            raise SourceError(f"{connection.base_url} did not answer as Agouti's API does.") from exc

    @staticmethod
    def _read(model: type[BaseModel], data: Any) -> Any:
        """Validates an answer.

        Args:
            model: What is expected.
            data: What came.

        Returns:
            The record.

        Raises:
            SourceError: it does not match.
        """
        try:
            return model.model_validate(data)
        except ValidationError as exc:
            raise SourceError(f"Agouti answered something unexpected: {exc.errors()[0]['msg']}.") from exc

    def projects(self, connection: AgoutiConnection) -> list[dict]:
        """See ``AgoutiGateway.projects``."""
        found = [self._read(_Project, p) for p in self._json(connection, "GET", "/me/projects")]
        return [{"id": p.id, "name": p.name or p.id} for p in found]

    @staticmethod
    def _project(project_id: str) -> str:
        """The path of a project, its id escaped.

        Args:
            project_id: The project.

        Returns:
            The path.

        Examples:
            >>> HttpAgoutiGateway._project("a/b")
            '/projects/a%2Fb'
        """
        return f"/projects/{quote(project_id, safe='')}"

    def exports(self, connection: AgoutiConnection, project_id: str) -> list[AgoutiExport]:
        """See ``AgoutiGateway.exports``."""
        data = self._json(connection, "GET", f"{self._project(project_id)}/exports")
        return [self._read(_Export, e).as_export() for e in data]

    def create_export(self, connection: AgoutiConnection, project_id: str) -> AgoutiExport:
        """See ``AgoutiGateway.create_export``."""
        data = self._json(connection, "POST", f"{self._project(project_id)}/exports", json={})
        return self._read(_Export, data).as_export()

    def export(self, connection: AgoutiConnection, project_id: str, export_id: str) -> AgoutiExport:
        """See ``AgoutiGateway.export``."""
        data = self._json(connection, "GET", f"{self._project(project_id)}/exports/{quote(export_id, safe='')}")
        return self._read(_Export, data).as_export()

    def download(self, connection: AgoutiConnection, project_id: str, export_id: str, target: Path) -> bool:
        """See ``AgoutiGateway.download``.

        A redirect to where the file is kept is followed without the key.
        """
        url = f"{connection.base_url}/v1{self._project(project_id)}/exports/{quote(export_id, safe='')}/archive"
        headers = {"X-API-KEY": connection.api_key or ""}
        try:
            with self._client() as client:
                response = client.send(client.build_request("GET", url, headers=headers), stream=True)
                if response.is_redirect:
                    # Wherever the file is kept, the key is not sent there.
                    location = response.url.join(response.headers["location"])
                    response.close()
                    response = client.send(client.build_request("GET", location), stream=True, follow_redirects=True)
                try:
                    if response.status_code == 204:
                        return False
                    self._check(response)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with target.open("wb") as out:
                        for chunk in response.iter_bytes():
                            out.write(chunk)
                finally:
                    response.close()
        except httpx.HTTPError as exc:
            raise SourceError(f"Could not download the export from Agouti: {exc}") from exc
        return True
