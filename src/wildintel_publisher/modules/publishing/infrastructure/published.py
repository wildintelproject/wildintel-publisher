"""PublishedRepositories over HTTP and the Hugging Face Hub."""
from __future__ import annotations

from pathlib import Path

import httpx
import yaml
from huggingface_hub import HfApi, hf_hub_download
from huggingface_hub.errors import EntryNotFoundError

from wildintel_publisher.modules.publishing.domain.ports import PublishedRepositories
from wildintel_publisher.modules.publishing.domain.previous import CITATION_FILENAME, Citation
from wildintel_publisher.shared.errors import RepositoryError

TIMEOUT = 30


def parse_citation(text: str) -> Citation:
    r"""Reads what the lookup needs of a ``CITATION.cff``.

    Args:
        text: The file.

    Returns:
        It; empty if the file is not a mapping.

    Examples:
        >>> citation = parse_citation("title: Lynx\nversion: 1.2\ndoi: 10.5281/zenodo.42")
        >>> citation.title, citation.version, citation.dois
        ('Lynx', '1.2', ['10.5281/zenodo.42'])
    """
    data = yaml.safe_load(text) or {}
    if not isinstance(data, dict):
        return Citation()
    dois = [str(data["doi"])] if data.get("doi") else []
    for ident in data.get("identifiers") or []:
        if isinstance(ident, dict) and ident.get("type") == "doi" and ident.get("value"):
            dois.append(str(ident["value"]).removeprefix("https://doi.org/"))  # as written before
    version = data.get("version")
    return Citation(
        title=data.get("title"), version=str(version) if version is not None else None, dois=dois,
        urls=[str(data[key]) for key in ("url", "repository") if data.get(key)],
    )


class HttpPublishedRepositories(PublishedRepositories):
    """``PublishedRepositories`` over HTTP and the Hugging Face Hub."""
    def hub_tags(self, repo_id: str, token: str | None, kind: str) -> list[str]:
        """See ``PublishedRepositories.hub_tags``."""
        return [tag.name for tag in HfApi(token=token).list_repo_refs(repo_id, repo_type=kind).tags]

    def hub_citation(self, repo_id: str, token: str | None, kind: str) -> Citation:
        """See ``PublishedRepositories.hub_citation``."""
        try:
            path = hf_hub_download(repo_id, CITATION_FILENAME, repo_type=kind, token=token)
        except EntryNotFoundError:
            return Citation()  # as for a record without one
        return parse_citation(Path(path).read_text(encoding="utf-8"))

    def _get(self, url: str) -> httpx.Response:
        """Asks for an address, following redirects.

        Args:
            url: The address.

        Returns:
            The answer.
        """
        return httpx.get(url, timeout=TIMEOUT, follow_redirects=True)

    def citation(self, url: str) -> Citation:
        """See ``PublishedRepositories.citation``."""
        response = self._get(url)
        return parse_citation(response.text) if response.status_code == 200 else Citation()

    def json(self, url: str) -> dict:
        """See ``PublishedRepositories.json``."""
        response = self._get(url)
        if response.status_code == 404:
            raise RepositoryError(f"{url} not found.")
        response.raise_for_status()
        return response.json()

    def json_list(self, url: str) -> list:
        """See ``PublishedRepositories.json_list``."""
        response = self._get(url)
        response.raise_for_status()
        body = response.json()
        return body if isinstance(body, list) else []
