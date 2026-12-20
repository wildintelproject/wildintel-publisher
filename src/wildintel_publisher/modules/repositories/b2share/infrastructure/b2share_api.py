"""B2ShareApi on B2SHARE's InvenioRDM API."""
from __future__ import annotations

from pathlib import Path
from typing import Optional
from urllib.parse import quote

import httpx

from wildintel_publisher.modules.repositories.b2share.domain.ports import B2ShareApi
from wildintel_publisher.modules.repositories.b2share.domain.record import SEARCH_MAX_PAGES, SEARCH_PAGE_SIZE, api_base_url
from wildintel_publisher.shared.downloads import save_download
from wildintel_publisher.shared.errors import RepositoryError


def _headers(token: str) -> dict:
    """The headers of a call.

    Args:
        token: The B2SHARE token.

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


class HttpB2ShareApi(B2ShareApi):
    """``B2ShareApi`` on B2SHARE's InvenioRDM API."""
    def token_status(self, environment: str, token: str) -> int:
        # There is no "who am I": listing one record stands for it.
        """See ``B2ShareApi.token_status``."""
        try:
            return httpx.get(
                f"{api_base_url(environment)}/records", headers={"Authorization": f"Bearer {token}"}, params={"size": 1},
                timeout=15,
            ).status_code
        except httpx.HTTPError as exc:
            raise RepositoryError(f"Could not reach B2SHARE: {exc}") from exc

    def create_draft(self, environment: str, token: str, body: dict) -> dict:
        """See ``B2ShareApi.create_draft``."""
        response = httpx.post(f"{api_base_url(environment)}/records", headers=_headers(token), json=body, timeout=60)
        _check_response(response, (200, 201), "Create B2SHARE draft")
        return response.json()

    def request_review(self, environment: str, token: str, record_id: str, community_id: str) -> None:
        """See ``B2ShareApi.request_review``."""
        response = httpx.put(
            f"{api_base_url(environment)}/records/{record_id}/draft/review", headers=_headers(token),
            json={"receiver": {"community": community_id}, "type": "community-submission"}, timeout=60,
        )
        _check_response(response, (200, 201), "Set B2SHARE community review request")

    def reserve_doi(self, environment: str, token: str, record_id: str) -> Optional[str]:
        # Not verified against a real upload that it works before there are files: failing is not fatal.
        """See ``B2ShareApi.reserve_doi``."""
        response = httpx.post(
            f"{api_base_url(environment)}/records/{record_id}/draft/pids/doi", headers=_headers(token), timeout=60,
        )
        _check_response(response, (200, 201), "Reserve a DOI for the B2SHARE draft")
        doi = (response.json().get("pids", {}).get("doi") or {}).get("identifier")
        return str(doi) if doi else None

    def new_version(self, environment: str, token: str, record_id: str) -> dict:
        # Not verified against a real upload that the new draft inherits the community.
        """See ``B2ShareApi.new_version``."""
        response = httpx.post(
            f"{api_base_url(environment)}/records/{record_id}/versions", headers=_headers(token), timeout=60,
        )
        _check_response(response, (201,), f"Create a new version of B2SHARE record {record_id}")
        return response.json()

    def update_draft(self, environment: str, token: str, record_id: str, body: dict) -> dict:
        """See ``B2ShareApi.update_draft``."""
        response = httpx.put(
            f"{api_base_url(environment)}/records/{record_id}/draft", headers=_headers(token), json=body, timeout=60,
        )
        _check_response(response, (200,), f"Update B2SHARE draft metadata for {record_id}")
        return response.json()

    def get(self, environment: str, token: str, record_id: str, draft: bool = False) -> dict:
        """See ``B2ShareApi.get``."""
        suffix = "/draft" if draft else ""
        response = httpx.get(
            f"{api_base_url(environment)}/records/{record_id}{suffix}", headers=_headers(token), timeout=60,
        )
        _check_response(response, (200,), "Fetch B2SHARE record")
        return response.json()

    def delete_file(self, environment: str, token: str, record_id: str, name: str) -> None:
        response = httpx.delete(
            f"{api_base_url(environment)}/records/{record_id}/draft/files/{quote(name)}", headers=_headers(token), timeout=60,
        )
        _check_response(response, (200, 204), f"Delete the old B2SHARE file: {name}")

    def upload_file(self, environment: str, token: str, record_id: str, path: Path) -> None:
        """See ``B2ShareApi.upload_file``. InvenioRDM takes three steps: name the file, send its content, commit it."""
        files = f"{api_base_url(environment)}/records/{record_id}/draft/files"
        name, key = path.name, quote(path.name)
        response = httpx.post(files, headers=_headers(token), json=[{"key": name}], timeout=60)
        _check_response(response, (200, 201), f"Initialize B2SHARE file upload: {name}")
        response = httpx.put(
            f"{files}/{key}/content",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/octet-stream"},
            content=path.read_bytes(), timeout=300,
        )
        _check_response(response, (200, 201), f"Upload file content to B2SHARE: {name}")
        response = httpx.post(f"{files}/{key}/commit", headers=_headers(token), timeout=60)
        _check_response(response, (200, 201), f"Commit B2SHARE file: {name}")

    def submit_for_review(self, environment: str, token: str, record_id: str) -> None:
        """See ``B2ShareApi.submit_for_review``."""
        response = httpx.post(
            f"{api_base_url(environment)}/records/{record_id}/draft/actions/submit-review", headers=_headers(token),
            json={}, timeout=60,
        )
        _check_response(response, (200, 201, 202), "Submit B2SHARE record for community review")

    def published(self, environment: str, token: str, query: Optional[str]) -> list[dict]:
        """See ``B2ShareApi.published``."""
        q = "is_published:true" if not query else f"is_published:true AND ({query})"
        found: list[dict] = []
        for page in range(1, SEARCH_MAX_PAGES + 1):
            response = httpx.get(
                f"{api_base_url(environment)}/user/records", headers=_headers(token),
                params={"q": q, "size": SEARCH_PAGE_SIZE, "page": page}, timeout=60,
            )
            _check_response(response, (200,), "List existing B2SHARE records")
            hits = response.json().get("hits", {})
            batch = hits.get("hits", [])
            found.extend(batch)
            total = hits.get("total")
            if len(batch) < SEARCH_PAGE_SIZE or (isinstance(total, int) and len(found) >= total):
                break
        return found

    def download_draft_files(self, environment: str, token: str, record_id: str, names: set[str], target_dir: Path) -> None:
        # The address a file is written to, read back (not verified against a real instance).
        """See ``B2ShareApi.download_draft_files``."""
        target_dir.mkdir(parents=True, exist_ok=True)
        for name in names:
            save_download(
                f"{api_base_url(environment)}/records/{record_id}/draft/files/{quote(name)}/content", target_dir, name,
                token=token, api_url=api_base_url(environment),
                check=lambda response: _check_response(response, (200,), f"Downloading {name} from B2SHARE"),
            )
