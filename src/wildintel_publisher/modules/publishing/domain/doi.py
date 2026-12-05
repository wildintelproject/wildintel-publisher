"""Which DOIs the repositories of a publication have, and which one each should cite first."""
from __future__ import annotations

from typing import NamedTuple, Optional

from wildintel_publisher.modules.repositories.b2share.domain import record as b2share
from wildintel_publisher.modules.repositories.hfh.domain import repository as hfh
from wildintel_publisher.modules.repositories.zenodo.domain import deposit as zenodo

REPO_RULES = {"hfh": hfh, "zenodo": zenodo, "b2share": b2share}
REPO_LABELS = {"hfh": "Hugging Face Hub", "zenodo": "Zenodo", "b2share": "B2SHARE (EUDAT)"}


class RepoIdentifier(NamedTuple):
    """The DOI a repository has.

    Attributes:
        repo: The repository.
        value: The DOI.
        url: Its address.
    """
    repo: str
    value: str
    url: str


def provides_doi(repo: str) -> bool:
    """Whether a repository gives DOIs of its own.

    Args:
        repo: The repository.

    Returns:
        True when it does.

    Examples:
        >>> provides_doi("zenodo"), provides_doi("hfh")
        (True, False)
    """
    return REPO_RULES[repo].PROVIDES_DOI


def identifier_of(repo: str, record: dict) -> Optional[RepoIdentifier]:
    """The DOI in a repository's own record, if it has one yet.

    Args:
        repo: The repository.
        record: Its record.

    Returns:
        The DOI, or None. Of B2SHARE only a real DOI: its other PID comes after publishing, when the crossing is over.

    Examples:
        >>> identifier_of("zenodo", {"doi": "10.5281/zenodo.42"}).url
        'https://doi.org/10.5281/zenodo.42'
        >>> identifier_of("b2share", {"pid": "x", "pid_kind": "handle"}) is None
        True
    """
    if repo == "zenodo":
        value = record.get("doi")
    elif repo == "b2share" and record.get("pid_kind") == "doi":
        value = record.get("pid")
    else:
        value = None
    return RepoIdentifier(repo=repo, value=value, url=f"https://doi.org/{value}") if value else None


def primary_source(repo: str, chosen: Optional[str], others: list[RepoIdentifier]) -> Optional[str]:
    """The repository whose DOI is the main one of another.

    Args:
        repo: The repository.
        chosen: The one chosen, or None.
        others: The DOIs of the other repositories.

    Returns:
        The chosen one; else, for a repository with no DOI of its own, the only candidate.

    Examples:
        >>> primary_source("hfh", None, [RepoIdentifier("zenodo", "10.5281/zenodo.42", "u")])
        'zenodo'
    """
    if not provides_doi(repo) and chosen is None and len(others) == 1:
        return others[0].repo
    return chosen
