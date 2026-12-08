"""Finding the latest version of a published dataset on every repository, following their links from one identifier."""
from __future__ import annotations

from typing import Optional

from wildintel_publisher.modules.repositories.b2share.domain import record as b2share
from wildintel_publisher.modules.repositories.gbif.domain import registry as gbif
from wildintel_publisher.modules.publishing.domain.ports import PublishedRepositories, PublishingConfig
from wildintel_publisher.modules.publishing.domain.previous import (
    CITATION_FILENAME,
    Citation,
    Environment,
    FoundGbif,
    FoundHfh,
    FoundRecord,
    PreviousVersion,
    Repo,
    Visit,
    is_doi,
    HFH_MODEL_PREFIX,
    links_from,
    normalize,
    other_environment,
)
from wildintel_publisher.modules.products.domain.hub import DATASET, MODEL, hub_url
from wildintel_publisher.modules.products.domain.versions import highest_version
from wildintel_publisher.modules.repositories.zenodo.domain import deposit as zenodo
from wildintel_publisher.shared.errors import RepositoryError


# Relations to something else: what a model was trained on and its code are not copies of it.
_NOT_THE_SAME = {"isDerivedFrom", "isSupplementedBy"}


def _related(metadata: dict) -> list[str]:
    """The related identifiers of a record that can be the same publication elsewhere.

    Args:
        metadata: Its metadata.

    Returns:
        Them, as texts.

    Examples:
        >>> _related({"related_identifiers": [{"identifier": "https://example.org"}, "x"]})
        ['https://example.org']
    """
    return [
        str(r.get("identifier", "")) for r in metadata.get("related_identifiers") or []
        if isinstance(r, dict) and r.get("relation") not in _NOT_THE_SAME
    ]


class PreviousVersionLookup:
    """Finds what was published of an earlier version, following the links between repositories."""

    def __init__(self, repositories: PublishedRepositories, config: PublishingConfig) -> None:
        """Sets up the lookup.

        Args:
            repositories: Reads what is published.
            config: The settings.
        """
        self._repositories, self._config = repositories, config

    def _visit_hfh(self, identifier: str, result: PreviousVersion) -> Visit:
        """Reads a repository of Hugging Face.

        Args:
            identifier: ``owner/name``, of a dataset or, if there is no such dataset, of a model; ``models/owner/name``
                of a model.
            result: Where what is found goes.

        Returns:
            What it says.
        """
        token = self._config.settings().HFH.token or None
        repo_id = identifier.removeprefix(HFH_MODEL_PREFIX)
        kind = MODEL if identifier.startswith(HFH_MODEL_PREFIX) else DATASET
        try:
            tags = self._repositories.hub_tags(repo_id, token, kind)
        except Exception as missing:
            if kind == MODEL:
                raise
            try:
                tags, kind = self._repositories.hub_tags(repo_id, token, MODEL), MODEL
            except Exception:
                raise missing
        result.hfh = FoundHfh(repo_id=repo_id, url=hub_url(repo_id, kind), version=highest_version(tags))
        citation = self._repositories.hub_citation(repo_id, token, kind)
        return Visit(title=citation.title, links=links_from(citation, []))

    def _latest(self, api: str, record_id: str) -> tuple[dict, str, dict, Citation]:
        """The latest version of a record of Zenodo or B2SHARE.

        Args:
            api: Address of the API.
            record_id: Any of its versions.

        Returns:
            The record, its id, its metadata and its citation.
        """
        latest = self._repositories.json(f"{api}/records/{record_id}/versions/latest")
        latest_id = str(latest["id"])
        citation = self._repositories.citation(f"{api}/records/{latest_id}/files/{CITATION_FILENAME}/content")
        return latest, latest_id, latest.get("metadata") or {}, citation

    def _visit_zenodo(self, record_id: str, environment: Environment, result: PreviousVersion) -> Visit:
        """Reads a record of Zenodo.

        Args:
            record_id: The record.
            environment: Sandbox or production.
            result: Where what is found goes.

        Returns:
            What it says.
        """
        latest, latest_id, metadata, citation = self._latest(zenodo.api_base_url(environment), record_id)
        result.zenodo = FoundRecord(
            record_id=latest_id, environment=environment,
            url=(latest.get("links") or {}).get("html") or f"{zenodo.base_url(environment)}/records/{latest_id}",
            doi=latest.get("doi") or metadata.get("doi"), title=metadata.get("title"),
            version=metadata.get("version") or citation.version,
        )
        return Visit(title=metadata.get("title"), links=links_from(citation, _related(metadata)))

    def _visit_b2share(self, record_id: str, environment: Environment, result: PreviousVersion) -> Visit:
        """Reads a record of B2SHARE.

        Args:
            record_id: The record.
            environment: Sandbox or production.
            result: Where what is found goes.

        Returns:
            What it says.
        """
        latest, latest_id, metadata, citation = self._latest(b2share.api_base_url(environment), record_id)
        pid, _ = b2share.extract_pid(latest)
        result.b2share = FoundRecord(
            record_id=latest_id, environment=environment,
            url=b2share.build_record_url(b2share.base_url(environment), latest) or "",
            doi=pid, title=metadata.get("title"), version=metadata.get("version") or citation.version,
        )
        return Visit(title=metadata.get("title"), links=links_from(citation, _related(metadata)))

    def _visit_gbif(self, identifier: str, environment: Environment, result: PreviousVersion) -> Visit:
        """Reads a dataset of GBIF.

        Args:
            identifier: Its key or DOI.
            environment: Sandbox or production.
            result: Where what is found goes.

        Returns:
            What it says.

        Raises:
            RepositoryError: it cannot be read.
        """
        api = f"{gbif.REGISTRY_BASE_URLS[environment]}/v1"
        if is_doi(identifier):
            matches = self._repositories.json(f"{api}/dataset/doi/{identifier}").get("results") or []
            if not matches:
                raise RepositoryError(f"no GBIF dataset with DOI {identifier}.")
            identifier = matches[0]["key"]
        dataset = self._repositories.json(f"{api}/dataset/{identifier}")
        endpoints = self._repositories.json_list(f"{api}/dataset/{identifier}/endpoint")
        result.gbif = FoundGbif(
            dataset_key=identifier, environment=environment,
            url=gbif.DATASET_PAGE_URL_TEMPLATES[environment].format(key=identifier),
            doi=dataset.get("doi"), title=dataset.get("title"),
        )
        # Its CAMTRAP_DP endpoint is the archive this tool registered, on HFH when it was published there.
        archives = [str(e.get("url", "")) for e in endpoints if e.get("type") == gbif.ENDPOINT_TYPE]
        return Visit(title=dataset.get("title"), links=links_from(Citation(), archives))

    def _visit_first(
        self, repo: Repo, identifier: str, environments: list[Environment], result: PreviousVersion,
    ) -> Visit:
        """Reads a record in the first environment that has it.

        Args:
            repo: The repository.
            identifier: The record.
            environments: Where to look, in order.
            result: Where what is found goes.

        Returns:
            What it says.

        Raises:
            Exception: the failure of the first environment, if none has it.
        """
        if repo == "hfh":
            return self._visit_hfh(identifier, result)
        visit = {"zenodo": self._visit_zenodo, "b2share": self._visit_b2share, "gbif": self._visit_gbif}[repo]
        error: Exception | None = None
        for environment in environments:
            try:
                return visit(identifier, environment, result)
            except Exception as exc:  # e.g. not found in this environment
                error = error or exc
        raise error or RepositoryError(f"No environment to read {identifier!r} from.")

    def lookup(self, repo: Repo, identifier: str) -> PreviousVersion:
        """See ``PublishingService.find_previous_version``."""
        settings = self._config.settings()
        default_env: dict[Repo, Environment] = {
            "zenodo": settings.ZENODO.environment or "sandbox",
            "b2share": settings.B2SHARE.environment or "sandbox",
            "gbif": settings.GBIF.environment or "sandbox",
        }
        start = repo
        start_id, start_env = normalize(start, identifier)
        result = PreviousVersion()
        pending = [(start, start_id, start_env)]
        seen: set[Repo] = set()
        titles: dict[Repo, Optional[str]] = {}
        while pending:
            repo, identifier, environment = pending.pop(0)
            if repo in seen:
                continue
            seen.add(repo)
            # With none known (a bare id or DOI: both environments look alike), the configured one first, then the other.
            candidates: list[Environment] = []
            if environment:
                candidates = [environment]
            elif first := default_env.get(repo):  # Hugging Face has none
                candidates = [e for e in (first, other_environment(first)) if e]
            try:
                visit = self._visit_first(repo, identifier, candidates, result)
            except Exception as exc:
                if repo == start:
                    raise RepositoryError(f"Could not read {identifier!r}: {exc}") from exc
                result.warnings.append(f"Found a link to {repo} ({identifier}), but couldn't read it: {exc}")
                continue
            titles[repo] = visit.title
            # No environment is inherited along a link: each repository's is its own.
            pending.extend(link for link in visit.links if link[0] not in seen)

        result.title = titles.get(start) or next((t for t in titles.values() if t), None)
        result.version = highest_version([
            result.hfh.version if result.hfh else None,
            result.zenodo.version if result.zenodo else None,
            result.b2share.version if result.b2share else None,
        ])
        return result
