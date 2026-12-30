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
_HFH_MODEL_URL = re.compile(r"huggingface\.co/(?!datasets/|spaces/|settings/)([\w.-]+/[\w.-]+)")
# What the identifier of a model of the Hub begins with, to tell it from a dataset of the same name.
HFH_MODEL_PREFIX = "models/"
_ZENODO_DOI = re.compile(r"^10\.\d{4,9}/zenodo\.(\d+)$", re.IGNORECASE)
_ZENODO_URL = re.compile(r"(sandbox\.)?zenodo\.org/(?:records?|deposit|uploads)/(\d+)")
_B2SHARE_DOI = re.compile(r"^10\.\d{4,9}/b2share\.([a-z0-9]{5}-[a-z0-9]{5})$", re.IGNORECASE)
_B2SHARE_URL = re.compile(r"(trng-)?b2share\.eudat\.eu/records/([a-z0-9]{5}-[a-z0-9]{5})")
_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_GBIF_URL = re.compile(rf"(gbif-test\.org|gbif\.org)/(?:v1/)?dataset/({_UUID})", re.IGNORECASE)
_DOI = re.compile(r"^10\.\d{4,9}/\S+$")


@dataclass
class FoundHfh:
    """A dataset found on Hugging Face.

    Attributes:
        repo_id: ``owner/name``.
        url: Its page.
        version: Its highest version tag: the version last published there.
    """
    repo_id: str
    url: str
    # Its highest version tag: the version last published there.
    version: Optional[str] = None


@dataclass
class FoundRecord:
    # Always the LATEST version's record: a new version is made from it.
    """A record found on Zenodo or B2SHARE.

    Attributes:
        record_id: Always that of the latest version, from which a new one is made.
        environment: Sandbox or production.
        url: Its page.
        doi: Its DOI.
        title: Its title.
        version: Its version.
    """
    record_id: str
    environment: Environment
    url: str
    doi: Optional[str] = None
    title: Optional[str] = None
    version: Optional[str] = None


@dataclass
class FoundGbif:
    """A dataset found on GBIF. It has no versions: a new one updates this same dataset.

    Attributes:
        dataset_key: Its key.
        environment: Sandbox or production.
        url: Its page.
        doi: Its DOI.
        title: Its title.
    """

    dataset_key: str
    environment: Environment
    url: str
    doi: Optional[str] = None
    title: Optional[str] = None


@dataclass
class PreviousVersion:
    """What was published of an earlier version of a dataset.

    Attributes:
        title: Its title.
        version: The highest version found.
        hfh: What Hugging Face has, or None.
        zenodo: What Zenodo has, or None.
        b2share: What B2SHARE has, or None.
        gbif: What GBIF has, or None.
        warnings: What was linked to and could not be read.
    """
    title: Optional[str] = None
    version: Optional[str] = None
    hfh: Optional[FoundHfh] = None
    zenodo: Optional[FoundRecord] = None
    b2share: Optional[FoundRecord] = None
    gbif: Optional[FoundGbif] = None
    warnings: list[str] = field(default_factory=list)


@dataclass
class Citation:
    """What the lookup needs of a ``CITATION.cff`` this tool wrote.

    Attributes:
        title: The title.
        version: The version.
        dois: Every DOI.
        urls: Its addresses.
    """

    title: Optional[str] = None
    version: Optional[str] = None
    dois: list[str] = field(default_factory=list)
    urls: list[str] = field(default_factory=list)


@dataclass
class Visit:
    """What one repository says.

    Attributes:
        title: The title there.
        links: The other repositories it points at, as (repository, identifier, environment or None).
    """

    title: Optional[str] = None
    links: list[Link] = field(default_factory=list)


def _zenodo_of(doi: str) -> Optional[Environment]:
    """Which Zenodo gave a DOI, by its prefix.

    Args:
        doi: The DOI.

    Returns:
        The environment, or None for a prefix that is not one of Zenodo's two.

    Examples:
        >>> _zenodo_of("10.5072/zenodo.1"), _zenodo_of("10.5281/zenodo.1")
        ('sandbox', 'production')
    """
    prefix = doi.split("/", 1)[0]
    return "sandbox" if prefix == "10.5072" else "production" if prefix == "10.5281" else None


def links_from(citation: Citation, related_urls: list[str]) -> list[Link]:
    """The repositories a record points at.

    Args:
        citation: Its citation.
        related_urls: Its related addresses.

    Returns:
        One link per DOI and per dataset of Hugging Face; a DOI that is neither Zenodo's nor B2SHARE's is taken for GBIF's.

    Examples:
        >>> links_from(Citation(dois=["10.5281/zenodo.42"], urls=["https://huggingface.co/datasets/me/lynx"]), [])
        [('zenodo', '42', 'production'), ('hfh', 'me/lynx', None)]
    """
    links: list[Link] = []
    for doi in citation.dois:
        if match := _ZENODO_DOI.match(doi):
            links.append(("zenodo", match.group(1), _zenodo_of(doi)))
        elif match := _B2SHARE_DOI.match(doi):
            links.append(("b2share", match.group(1), None))
        else:
            # Any other DOI this tool crosses is GBIF's.
            links.append(("gbif", doi, None))
    for url in [*citation.urls, *related_urls]:
        if match := _HFH_URL.search(url):
            links.append(("hfh", match.group(1), None))
        elif match := _HFH_MODEL_URL.search(url):
            links.append(("hfh", HFH_MODEL_PREFIX + match.group(1), None))
    return links


def is_doi(identifier: str) -> bool:
    """Whether an identifier is a DOI.

    Args:
        identifier: The identifier.

    Returns:
        True when it looks like one.

    Examples:
        >>> is_doi("10.5281/zenodo.42"), is_doi("42")
        (True, False)
    """
    return bool(_DOI.match(identifier))


def normalize(repo: Repo, identifier: str) -> tuple[str, Optional[Environment]]:
    """Reads an identifier of a repository: a bare id, a URL or a DOI.

    Args:
        repo: The repository.
        identifier: What was given.

    Returns:
        The id, and the environment if the URL says which one.

    Raises:
        InvalidValue: it is not one of that repository.

    Examples:
        >>> normalize("zenodo", "https://sandbox.zenodo.org/records/42")
        ('42', 'sandbox')
        >>> normalize("hfh", " me/lynx ")
        ('me/lynx', None)
        >>> normalize("hfh", "https://huggingface.co/me/detector")
        ('models/me/detector', None)
    """
    value = identifier.strip().removeprefix("https://doi.org/").removeprefix("http://doi.org/")
    if repo == "hfh":
        if match := _HFH_URL.search(value):
            return match.group(1), None
        if match := _HFH_MODEL_URL.search(value):
            return HFH_MODEL_PREFIX + match.group(1), None
        if re.fullmatch(r"[\w.-]+/[\w.-]+", value):
            return value, None
        raise InvalidValue(f"{identifier!r} is not a Hugging Face Hub dataset (expected owner/name or its URL).")
    if repo == "zenodo":
        if match := _ZENODO_URL.search(value):
            return match.group(2), "sandbox" if match.group(1) else "production"
        if match := _ZENODO_DOI.match(value):
            return match.group(1), _zenodo_of(value)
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
    """The other environment.

    Args:
        environment: One of them, or None.

    Returns:
        The other one, or None.

    Examples:
        >>> other_environment("sandbox"), other_environment(None)
        ('production', None)
    """
    others: dict[Environment, Environment] = {"sandbox": "production", "production": "sandbox"}
    return others.get(environment) if environment else None
