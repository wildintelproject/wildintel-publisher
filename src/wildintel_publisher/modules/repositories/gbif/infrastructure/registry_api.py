"""GBIFRegistry on GBIF's Registry API (Basic Auth, no token)."""
from __future__ import annotations

import httpx

from wildintel_publisher.modules.repositories.gbif.domain.ports import GBIFRegistry
from wildintel_publisher.modules.repositories.gbif.domain.registry import REGISTRY_BASE_URLS
from wildintel_publisher.shared.errors import RepositoryError

PAGE_SIZE = 100


def _check(response: httpx.Response, expected: tuple, context: str) -> None:
    """Refuses an answer that was not expected.

    Args:
        response: The answer.
        expected: The statuses that are fine.
        context: What was being done, for the message.

    Raises:
        RepositoryError: with the status and what GBIF said.
    """
    if response.status_code in expected:
        return
    try:
        body = response.json()
    except Exception:
        body = response.text
    raise RepositoryError(f"{context} failed. HTTP status={response.status_code}. Response={body}")


class HttpGBIFRegistry(GBIFRegistry):
    """``GBIFRegistry`` on GBIF's Registry API, with Basic Auth."""
    def _url(self, environment: str, path: str) -> str:
        """The address of a call.

        Args:
            environment: ``sandbox`` or ``production``.
            path: The path, without the version.

        Returns:
            The address.
        """
        return f"{REGISTRY_BASE_URLS[environment]}/v1/{path}"

    def login_status(self, environment: str, username: str, password: str) -> int:
        # The Basic-Auth "am I who I say" endpoint: the Registry has no token to check.
        """See ``GBIFRegistry.login_status``."""
        return httpx.get(self._url(environment, "user/login"), auth=(username, password), timeout=15).status_code

    def published_datasets(self, environment: str, organization_key: str) -> list[dict]:
        """See ``GBIFRegistry.published_datasets``."""
        datasets: list[dict] = []
        offset = 0
        while True:
            response = httpx.get(
                self._url(environment, f"organization/{organization_key}/publishedDataset"),
                params={"limit": PAGE_SIZE, "offset": offset}, timeout=60,
            )
            _check(response, (200,), "List organization's published datasets")
            page = response.json()
            datasets.extend(page["results"])
            if page.get("endOfRecords", True):
                return datasets
            offset += PAGE_SIZE

    def create_dataset(self, environment: str, auth: tuple[str, str], payload: dict) -> str:
        """See ``GBIFRegistry.create_dataset``."""
        response = httpx.post(self._url(environment, "dataset"), json=payload, auth=auth, timeout=60)
        _check(response, (200, 201), "Register GBIF dataset")
        return response.json()

    def update_dataset(self, environment: str, auth: tuple[str, str], key: str, payload: dict) -> None:
        """See ``GBIFRegistry.update_dataset``."""
        response = httpx.put(self._url(environment, f"dataset/{key}"), json={**payload, "key": key}, auth=auth, timeout=60)
        _check(response, (200, 204), "Update GBIF dataset")

    def replace_endpoint(self, environment: str, auth: tuple[str, str], key: str, endpoint_type: str, url: str) -> None:
        """See ``GBIFRegistry.replace_endpoint``."""
        endpoints = self._url(environment, f"dataset/{key}/endpoint")
        response = httpx.get(endpoints, auth=auth, timeout=60)
        _check(response, (200,), "Fetch GBIF dataset endpoints")
        stale = [endpoint["key"] for endpoint in response.json() if endpoint.get("type") == endpoint_type]
        # Added before the old ones go: if either step fails, the dataset is never left without one.
        added = httpx.post(endpoints, json={"type": endpoint_type, "url": url}, auth=auth, timeout=60)
        _check(added, (200, 201), "Add GBIF dataset endpoint")
        for endpoint_key in stale:
            deleted = httpx.delete(f"{endpoints}/{endpoint_key}", auth=auth, timeout=60)
            _check(deleted, (200, 204), "Delete stale GBIF dataset endpoint")

    def dataset(self, environment: str, auth: tuple[str, str], key: str) -> dict:
        """See ``GBIFRegistry.dataset``."""
        response = httpx.get(self._url(environment, f"dataset/{key}"), auth=auth, timeout=60)
        _check(response, (200,), "Fetch GBIF dataset")
        return response.json()
