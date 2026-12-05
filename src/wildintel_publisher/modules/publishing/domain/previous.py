"""An already published dataset, found from any one of its identifiers: what is found and how identifiers are read.

The repositories point at each other through what this tool publishes: HFH's CITATION.cff carries the DOIs of the
others; Zenodo's and B2SHARE's carry each other's; GBIF's CAMTRAP_DP endpoint is the archive on HFH; and Zenodo/B2SHARE
records name the HFH dataset as related (only those published since that was added)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal, Optional

from wildintel_publisher.shared.errors import InvalidValue
from wildintel_publisher.shared.environment import Environment

Repo = Literal["hfh", "zenodo", "b2share", "gbif"]
Link = tuple[Repo, str, Optional[Environment]]

CITATION_FILENAME = "CITATION.cff"

_HFH_URL = re.compile(r"huggingface\.co/datasets/([\w.-]+/[\w.-]+)")
_ZENODO_DOI = re.compile(r"^10\.\d{4,9}/zenodo\.(\d+)$", re.IGNORECASE)
_ZENODO_URL = re.compile(r"(sandbox\.)?zenodo\.org/(?:records?|deposit|uploads)/(\d+)")
_B2SHARE_DOI = re.compile(r"^10\.\d{4,9}/b2share\.([a-z0-9]{5}-[a-z0-9]{5})$", re.IGNORECASE)
_B2SHARE_URL = re.compile(r"(trng-)?b2share\.eudat\.eu/records/([a-z0-9]{5}-[a-z0-9]{5})")
_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_GBIF_URL = re.compile(rf"(gbif-test\.org|gbif\.org)/(?:v1/)?dataset/({_UUID})", re.IGNORECASE)
_DOI = re.compile(r"^10\.\d{4,9}/\S+$")


@dataclass
class FoundHfh:
    repo_id: str
    url: str
    # Its highest version tag: the version last published there.
    version: Optional[str] = None


@dataclass
class FoundRecord:
    # Always the LATEST version's record: a new version is made from it.
    record_id: str
    environment: Environment
    url: str
    doi: Optional[str] = None
    title: Optional[str] = None
    version: Optional[str] = None


@dataclass
class FoundGbif:
    """GBIF datasets have no versions: a new one updates this same dataset."""

    dataset_key: str
    environment: Environment
    url: str
    doi: Optional[str] = None
    title: Optional[str] = None


@dataclass
class PreviousVersion:
    title: Optional[str] = None
    version: Optional[str] = None
    hfh: Optional[FoundHfh] = None
    zenodo: Optional[FoundRecord] = None
    b2share: Optional[FoundRecord] = None
    gbif: Optional[FoundGbif] = None
    warnings: list[str] = field(default_factory=list)


@dataclass
class Citation:
    """What the lookup needs of a CITATION.cff this tool wrote."""

    title: Optional[str] = None
    version: Optional[str] = None
    dois: list[str] = field(default_factory=list)
    urls: list[str] = field(default_factory=list)


@dataclass
class Visit:
    """What one repository says, with the other repositories it points at."""

    title: Optional[str] = None
    links: list[Link] = field(default_factory=list)


def links_from(citation: Citation, related_urls: list[str]) -> list[Link]:
    links: list[Link] = []
    for doi in citation.dois:
        if match := _ZENODO_DOI.match(doi):
            links.append(("zenodo", match.group(1), None))
        elif match := _B2SHARE_DOI.match(doi):
            links.append(("b2share", match.group(1), None))
        else:
            # Any other DOI this tool crosses is GBIF's.
            links.append(("gbif", doi, None))
    for url in [*citation.urls, *related_urls]:
        if match := _HFH_URL.search(url):
            links.append(("hfh", match.group(1), None))
    return links


def is_doi(identifier: str) -> bool:
    return bool(_DOI.match(identifier))


def normalize(repo: Repo, identifier: str) -> tuple[str, Optional[Environment]]:
    """A bare id/repo_id, a URL or a DOI -> (id, environment if the URL
    says which one)."""
    value = identifier.strip().removeprefix("https://doi.org/").removeprefix("http://doi.org/")
    if repo == "hfh":
        if match := _HFH_URL.search(value):
            return match.group(1), None
        if re.fullmatch(r"[\w.-]+/[\w.-]+", value):
            return value, None
        raise InvalidValue(f"{identifier!r} is not a Hugging Face Hub dataset (expected owner/name or its URL).")
    if repo == "zenodo":
        if match := _ZENODO_URL.search(value):
            return match.group(2), "sandbox" if match.group(1) else "production"
        if match := _ZENODO_DOI.match(value):
            return match.group(1), None
        if value.isdigit():
            return value, None
        raise InvalidValue(f"{identifier!r} is not a Zenodo record (expected its numeric id, URL or DOI).")
    if repo == "gbif":
        if match := _GBIF_URL.search(value):
            return match.group(2).lower(), "sandbox" if "gbif-test" in match.group(1).lower() else "production"
        if re.fullmatch(_UUID, value, re.IGNORECASE):
            return value.lower(), None
        if _DOI.match(value):
            return value, None
        raise InvalidValue(f"{identifier!r} is not a GBIF dataset (expected its key, URL or DOI).")
    if match := _B2SHARE_URL.search(value):
        return match.group(2), "sandbox" if match.group(1) else "production"
    if match := _B2SHARE_DOI.match(value):
        return match.group(1), None
    if re.fullmatch(r"[a-z0-9]{5}-[a-z0-9]{5}", value, re.IGNORECASE):
        return value.lower(), None
    raise InvalidValue(f"{identifier!r} is not a B2SHARE record (expected its id, URL or DOI).")


def other_environment(environment: Optional[Environment]) -> Optional[Environment]:
    others: dict[Environment, Environment] = {"sandbox": "production", "production": "sandbox"}
    return others.get(environment) if environment else None
