"""ZenodoApi on Zenodo's REST API (the legacy deposit API, and InvenioRDM's for what only it has)."""
from __future__ import annotations

from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

import httpx

from wildintel_publisher.modules.repositories.zenodo.domain.deposit import SEARCH_MAX_PAGES, SEARCH_PAGE_SIZE, api_base_url
from wildintel_publisher.modules.repositories.zenodo.domain.ports import ZenodoApi
from wildintel_publisher.shared.downloads import save_download
from wildintel_publisher.shared.errors import RepositoryError

# The only hosts the token goes to.
_HOSTS = tuple(urlsplit(api_base_url(e)).netloc for e in ("sandbox", "production"))


def _headers(token: str) -> dict:
    """The headers of a call.

    Args:
        token: The Zenodo token.

    Returns:
        Them.
    """
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def _check_response(response: httpx.Response, expected: tuple, context: str) -> None:
    """Checks the status of an answer.

    Args:
        response: The answer.
        expected: The statuses that are fine.
        context: What was being done.

    Raises:
        RepositoryError: It is another status.
    """
    if response.status_code in expected:
        return
    try:
        body = response.json()
    except Exception:
        body = response.text
    raise RepositoryError(f"{context} failed. HTTP status={response.status_code}. Response={body}")


def _iter_file(fh, chunk_size: int = 8 * 1024 * 1024):
    """A file in pieces, to send it without reading it whole.

    Args:
        fh: The open file.
        chunk_size: The size of each piece.

    Returns:
        A generator of them.
    """
    while chunk := fh.read(chunk_size):
        yield chunk


def set_default_preview(
    api_base_url: str, token: str, deposition_id: int, filename: Optional[str],
    copyright_text: Optional[str] = None,
) -> None:
    """Sets, on a draft, what only Zenodo's InvenioRDM API exposes: the file previewed first and the copyright.

    A full GET and PUT, since the PUT replaces the whole draft. It must run after the last change of metadata through the legacy API, which silently resets them (checked against sandbox.zenodo.org).

    Args:
        api_base_url: The address of the API.
        token: The Zenodo token.
        deposition_id: The deposition.
        filename: The file; None for none.
        copyright_text: The copyright, if any.

    Raises:
        RepositoryError: Zenodo answers with an error.
    """
    url = f"{api_base_url}/records/{deposition_id}/draft"
    headers = {**_headers(token), "Accept": "application/vnd.inveniordm.v1+json"}
    response = httpx.get(url, headers=headers, timeout=60)
    _check_response(response, (200,), "Fetch Zenodo draft")
    draft = response.json()
    body = {key: draft[key] for key in ("metadata", "access", "pids", "custom_fields") if key in draft}
    body["files"] = {"enabled": True, **({"default_preview": filename} if filename else {})}
    if copyright_text:
        body["metadata"] = {**body.get("metadata", {}), "copyright": copyright_text}
    response = httpx.put(url, headers=headers, json=body, timeout=60)
    _check_response(response, (200,), "Update the Zenodo draft (default preview / copyright)")


class HttpZenodoApi(ZenodoApi):
    """``ZenodoApi`` on Zenodo's REST API: the legacy deposit API, and InvenioRDM's for what only it has."""
    def _depositions(self, environment: str, suffix: str = "") -> str:
        """The address of a call on depositions.

        Args:
            environment: ``sandbox`` or ``production``.
            suffix: What follows.

        Returns:
            The address.
        """
        return f"{api_base_url(environment)}/deposit/depositions{suffix}"

    def token_status(self, environment: str, token: str) -> int:
        # Zenodo has no "who am I": listing one deposition stands for it.
        """See ``ZenodoApi.token_status``."""
        try:
            return httpx.get(
                self._depositions(environment), headers={"Authorization": f"Bearer {token}"}, params={"size": 1}, timeout=15,
            ).status_code
        except httpx.HTTPError as exc:
            raise RepositoryError(f"Could not reach Zenodo: {exc}") from exc

    def create(self, environment: str, token: str) -> dict:
        """See ``ZenodoApi.create``."""
        response = httpx.post(self._depositions(environment), headers=_headers(token), json={}, timeout=60)
        _check_response(response, (200, 201), "Create Zenodo deposition")
        return response.json()

    def get(self, environment: str, token: str, deposition_id) -> dict:
        """See ``ZenodoApi.get``."""
        response = httpx.get(self._depositions(environment, f"/{deposition_id}"), headers=_headers(token), timeout=60)
        _check_response(response, (200,), "Fetch Zenodo deposition")
        return response.json()

    def update_metadata(self, environment: str, token: str, deposition_id, metadata: dict) -> dict:
        """See ``ZenodoApi.update_metadata``."""
        response = httpx.put(
            self._depositions(environment, f"/{deposition_id}"), headers=_headers(token), json={"metadata": metadata},
            timeout=60,
        )
        _check_response(response, (200, 201), "Update Zenodo deposition metadata")
        return response.json()

    def upload_file(self, bucket_url: str, token: str, path: Path) -> None:
        # Streamed from disk (archives can be tens of GB) with its length; the write timeout is per chunk.
        """See ``ZenodoApi.upload_file``."""
        headers = {
            "Authorization": f"Bearer {token}", "Content-Type": "application/octet-stream",
            "Content-Length": str(path.stat().st_size),
        }
        with path.open("rb") as fh:
            response = httpx.put(
                f"{bucket_url}/{path.name}", headers=headers, content=_iter_file(fh),
                timeout=httpx.Timeout(60, write=600, read=3600),
            )
        _check_response(response, (200, 201), f"Upload file to Zenodo: {path.name}")

    def set_default_preview(
        self, environment: str, token: str, deposition_id, filename: str | None, copyright_text: str | None = None,
    ) -> None:
        """See ``ZenodoApi.set_default_preview``."""
        set_default_preview(api_base_url(environment), token, deposition_id, filename, copyright_text=copyright_text)

    def publish(self, environment: str, token: str, deposition_id) -> None:
        """See ``ZenodoApi.publish``."""
        response = httpx.post(
            self._depositions(environment, f"/{deposition_id}/actions/publish"), headers=_headers(token), timeout=60,
        )
        _check_response(response, (200, 201, 202), "Publish Zenodo deposition")

    def new_version(self, environment: str, token: str, deposition_id) -> dict:
        """See ``ZenodoApi.new_version``. The answer of the action is the published deposition, with a ``latest_draft`` link: the draft is fetched from there."""
        response = httpx.post(
            self._depositions(environment, f"/{deposition_id}/actions/newversion"), headers=_headers(token), timeout=60,
        )
        _check_response(response, (201,), f"Create a new version of Zenodo deposition {deposition_id}")
        latest_draft = response.json().get("links", {}).get("latest_draft")
        if not latest_draft:
            raise RepositoryError(f"Zenodo's newversion response for deposition {deposition_id} has no links.latest_draft.")
        draft = httpx.get(latest_draft, headers=_headers(token), timeout=60)
        _check_response(draft, (200,), f"Fetch the new version of Zenodo deposition {deposition_id}")
        return draft.json()

    def delete_file(self, environment: str, token: str, deposition_id, file_id: str) -> None:
        """See ``ZenodoApi.delete_file``."""
        response = httpx.delete(
            self._depositions(environment, f"/{deposition_id}/files/{file_id}"), headers=_headers(token), timeout=60,
        )
        _check_response(response, (204,), f"Delete inherited file {file_id!r} from Zenodo deposition {deposition_id}")

    def published(self, environment: str, token: str, query: Optional[str]) -> list[dict]:
        """See ``ZenodoApi.published``."""
        params: dict = {"status": "published", "size": SEARCH_PAGE_SIZE}
        if query:
            params["q"] = query
        found: list[dict] = []
        for page in range(1, SEARCH_MAX_PAGES + 1):
            response = httpx.get(
                self._depositions(environment), headers=_headers(token), params={**params, "page": page}, timeout=60,
            )
            _check_response(response, (200,), "List existing Zenodo depositions")
            batch = response.json()
            found.extend(batch)
            if len(batch) < SEARCH_PAGE_SIZE:
                break
        return found

    def download_files(self, token: str, deposition: dict, target_dir: Path) -> None:
        """See ``ZenodoApi.download_files``."""
        target_dir.mkdir(parents=True, exist_ok=True)
        for info in deposition.get("files", []):
            name = info.get("filename") or info.get("key")
            links = info.get("links") or {}
            url = links.get("download") or links.get("self")
            if not name or not url:
                continue
            # Zenodo gives its links on the host of its API, sandbox or production as the deposition is.
            save_download(
                url, target_dir, name, token=token, api_url=f"https://{urlsplit(url).netloc}" if urlsplit(url).netloc in _HOSTS else "",
                check=lambda response: _check_response(response, (200,), f"Downloading {name} from Zenodo"),
            )
